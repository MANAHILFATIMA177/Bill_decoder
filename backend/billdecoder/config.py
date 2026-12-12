import os
from dataclasses import dataclass

from dotenv import load_dotenv

ALLOWED_MODELS = {
    "anthropic": {"claude-haiku-4-5"},
    "google": {"gemini-3.5-flash-lite", "gemini-3.1-flash-lite"},
    "openai": {"gpt-4.1-mini", "gpt-5-mini"},
    "groq": {"qwen/qwen3.8-27b"},
}


class ConfigError(Exception):
    """Bad or missing configuration. The CLI prints it and exits; the web API reports it as 503."""


@dataclass(frozen=True)
class Config:
    provider: str
    model: str
    api_key: str
    max_workers: int = 2
    min_interval: float = 0.0
    timeout: float = 90.0  # seconds, per model request


def load_config() -> Config:
    load_dotenv()
    provider = os.getenv("MODEL_PROVIDER", "").strip().lower()
    model = os.getenv("MODEL_NAME", "").strip()
    key = os.getenv("API_KEY", "").strip()
    if provider not in ALLOWED_MODELS:
        raise ConfigError(f"MODEL_PROVIDER must be one of {sorted(ALLOWED_MODELS)}")
    if model not in ALLOWED_MODELS[provider]:
        # Hard stop: using a non-listed model leads to disqualification.
        raise ConfigError(f"MODEL_NAME '{model}' is not an allowed {provider} model: "
                          f"{sorted(ALLOWED_MODELS[provider])}")
    if not key or key == "your-api-key-here":
        raise ConfigError("API_KEY is missing. Copy .env.example to .env and set it.")
    return Config(provider, model, key,
                  int(os.getenv("MAX_WORKERS", "2")),
                  float(os.getenv("MIN_SECONDS_BETWEEN_CALLS", "0")),
                  float(os.getenv("MODEL_TIMEOUT_SECONDS", "90")))
