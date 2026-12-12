"""Thin provider-agnostic wrapper (Anthropic / Google / OpenAI / Groq) with retries and JSON parsing."""
import base64
import json
import logging
import re
import threading
import time

from .config import Config

log = logging.getLogger(__name__)
Image = tuple[bytes, str]  # (data, mime)

# HTTP statuses that retrying can never fix (bad key, no access, malformed request, unknown model).
FATAL_STATUSES = {400, 401, 403, 404}


class LLMError(RuntimeError):
    """The model provider could not complete the request. `fatal` means retrying will not help."""

    def __init__(self, message: str, fatal: bool = False):
        super().__init__(message)
        self.fatal = fatal


def _status(e: Exception) -> int | None:
    for attr in ("status_code", "code", "status"):
        v = getattr(e, attr, None)
        if isinstance(v, int):
            return v
    return None


def parse_json(text: str) -> dict:
    """Parse JSON from a model reply, tolerating code fences and stray prose."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(text[start:end + 1])


class LLM:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._lock = threading.Lock()
        self._last_call = 0.0
        p = cfg.provider
        if p == "anthropic":
            import anthropic
            self._client = anthropic.Anthropic(api_key=cfg.api_key, timeout=cfg.timeout)
        elif p == "openai":
            import openai
            self._client = openai.OpenAI(api_key=cfg.api_key, timeout=cfg.timeout)
        elif p == "groq":  # Groq speaks the OpenAI API, so the openai package is enough
            import openai
            self._client = openai.OpenAI(api_key=cfg.api_key, timeout=cfg.timeout,
                                         base_url="https://api.groq.com/openai/v1")
        else:
            from google import genai
            from google.genai import types
            self._client = genai.Client(api_key=cfg.api_key,
                                        http_options=types.HttpOptions(timeout=int(cfg.timeout * 1000)))

    def _throttle(self):
        if self.cfg.min_interval <= 0:
            return
        with self._lock:
            wait = self._last_call + self.cfg.min_interval - time.time()
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.time()

    def _scrub(self, text: str) -> str:
        """Never let the API key reach logs or error messages."""
        return text.replace(self.cfg.api_key, "***") if self.cfg.api_key else text

    def complete(self, system: str, user: str, images: list[Image] | None = None,
                 json_output: bool = True, attempts: int = 4) -> str:
        last: Exception | None = None
        for i in range(attempts):
            try:
                self._throttle()
                return self._call(system, user, images or [], json_output)
            except Exception as e:  # network / rate limit / provider errors
                last = e
                status = _status(e)
                msg = self._scrub(str(e))[:300]
                if status in FATAL_STATUSES:  # wrong key / model / request: retrying only wastes time
                    raise LLMError(f"The model provider rejected the request (HTTP {status}): {msg}",
                                   fatal=True) from None
                if i == attempts - 1:
                    break
                delay = 2 ** (i + 1)
                log.warning("LLM call failed (%s); retry in %ss", msg, delay)
                time.sleep(delay)
        raise LLMError(f"The model provider did not respond after {attempts} attempts: "
                       f"{self._scrub(str(last))[:300]}")

    def complete_json(self, system: str, user: str, images: list[Image] | None = None,
                      attempts: int = 3) -> dict:
        """Call the model and parse JSON; re-ask when the reply isn't valid JSON."""
        last = None
        for _ in range(attempts):
            text = self.complete(system, user, images, json_output=True)
            try:
                return parse_json(text)
            except json.JSONDecodeError as e:
                last = e
                log.warning("Invalid JSON from model, retrying")
        raise LLMError(f"Model never returned valid JSON: {last}")

    def _call(self, system, user, images, json_output):
        p, m = self.cfg.provider, self.cfg.model
        if p == "anthropic":
            content = [{"type": "image", "source": {"type": "base64", "media_type": mt,
                        "data": base64.b64encode(d).decode()}} for d, mt in images]
            content.append({"type": "text", "text": user})
            r = self._client.messages.create(model=m, max_tokens=8000, temperature=0,
                                             system=system,
                                             messages=[{"role": "user", "content": content}])
            return "".join(b.text for b in r.content if b.type == "text")
        if p in ("openai", "groq"):
            content = [{"type": "text", "text": user}] + [
                {"type": "image_url", "image_url": {
                    "url": f"data:{mt};base64,{base64.b64encode(d).decode()}"}} for d, mt in images]
            kwargs = {"response_format": {"type": "json_object"}} if json_output else {}
            if not m.startswith("gpt-5"):  # gpt-5 family only supports default temperature
                kwargs["temperature"] = 0
            max_tokens = 8000
            if p == "groq":  # free tier allows 8K tokens/min: no reasoning, smaller reply budget
                kwargs["reasoning_effort"] = "none"
                max_tokens = 3000
            r = self._client.chat.completions.create(
                model=m, max_completion_tokens=max_tokens, **kwargs,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": content}])
            return r.choices[0].message.content or ""
        from google.genai import types
        parts = [types.Part.from_bytes(data=d, mime_type=mt) for d, mt in images] + [user]
        cfg = types.GenerateContentConfig(
            system_instruction=system, temperature=0,
            response_mime_type="application/json" if json_output else "text/plain")
        r = self._client.models.generate_content(model=m, contents=parts, config=cfg)
        return r.text or ""
