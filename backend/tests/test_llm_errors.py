"""Provider error handling in the LLM wrapper: fail fast on fatal errors, never leak the key."""
import pytest

from billdecoder.config import Config
from billdecoder.llm import LLM, LLMError


class HttpError(Exception):
    def __init__(self, status, msg="boom"):
        super().__init__(msg)
        self.status_code = status


def make(monkeypatch, errors):
    llm = LLM.__new__(LLM)
    llm.cfg = Config("openai", "gpt-4.1-mini", "sk-SECRETKEY1234567890", min_interval=0)
    import threading
    llm._lock, llm._last_call = threading.Lock(), 0.0
    calls = {"n": 0}

    def fake_call(*a):
        calls["n"] += 1
        raise errors
    monkeypatch.setattr(llm, "_call", fake_call)
    monkeypatch.setattr("billdecoder.llm.time.sleep", lambda s: None)
    return llm, calls


def test_auth_error_fails_fast_without_retrying(monkeypatch):
    llm, calls = make(monkeypatch, HttpError(401, "Incorrect API key sk-SECRETKEY1234567890"))
    with pytest.raises(LLMError) as ei:
        llm.complete("s", "u")
    assert ei.value.fatal and calls["n"] == 1
    assert "SECRETKEY" not in str(ei.value)


def test_transient_error_retries_then_gives_up(monkeypatch):
    llm, calls = make(monkeypatch, HttpError(503, "overloaded"))
    with pytest.raises(LLMError) as ei:
        llm.complete("s", "u", attempts=3)
    assert not ei.value.fatal and calls["n"] == 3


def test_rate_limit_is_retried(monkeypatch):
    llm, calls = make(monkeypatch, HttpError(429, "slow down"))
    with pytest.raises(LLMError):
        llm.complete("s", "u", attempts=2)
    assert calls["n"] == 2
