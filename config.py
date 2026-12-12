import math
import os
from dataclasses import dataclass

from dotenv import load_dotenv


DEFAULT_MODELS = {
    "gemini": "gemini-3.5-flash-lite",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
}


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    llm_model: str | None
    gemini_api_key: str | None
    openai_api_key: str | None
    anthropic_api_key: str | None
    adzuna_app_id: str | None
    adzuna_api_key: str | None
    adzuna_timeout_seconds: float
    adzuna_max_retries: int


def get_settings() -> Settings:
    """Load service settings; credentials are required only when their service is used."""
    load_dotenv()
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    if provider not in {"gemini", "openai", "anthropic"}:
        raise ValueError("LLM_PROVIDER must be gemini, openai, or anthropic")

    timeout_seconds = float(os.getenv("ADZUNA_TIMEOUT_SECONDS", "15"))
    max_retries = int(os.getenv("ADZUNA_MAX_RETRIES", "2"))
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("ADZUNA_TIMEOUT_SECONDS must be a positive number")
    if max_retries < 0:
        raise ValueError("ADZUNA_MAX_RETRIES must be zero or greater")
    if max_retries > 5:
        raise ValueError("ADZUNA_MAX_RETRIES must not exceed 5")

    return Settings(
        llm_provider=provider,
        llm_model=os.getenv("LLM_MODEL") or DEFAULT_MODELS[provider],
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        adzuna_app_id=os.getenv("ADZUNA_APP_ID") or None,
        adzuna_api_key=os.getenv("ADZUNA_API_KEY") or None,
        adzuna_timeout_seconds=timeout_seconds,
        adzuna_max_retries=max_retries,
    )
