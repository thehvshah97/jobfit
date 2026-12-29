"""Environment-backed runtime settings for jobfit."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def load_settings(env_file: Path | None = None) -> "Settings":
    if env_file and env_file.exists():
        load_dotenv(env_file)
    else:
        load_dotenv()
    return Settings(
        default_country=os.getenv("JOBFIT_DEFAULT_COUNTRY", "in").strip().lower() or "in",
        llm_provider=os.getenv("JOBFIT_LLM_PROVIDER", "local").strip().lower() or "local",
        llm_model=os.getenv("JOBFIT_LLM_MODEL", "").strip() or None,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip() or None,
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip() or None,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip() or None,
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/"),
        adzuna_app_id=os.getenv("ADZUNA_APP_ID", "").strip() or None,
        adzuna_app_key=os.getenv("ADZUNA_APP_KEY", "").strip() or None,
        serpapi_api_key=os.getenv("SERPAPI_API_KEY", "").strip() or None,
        hunter_api_key=os.getenv("HUNTER_API_KEY", "").strip() or None,
    )


@dataclass(frozen=True)
class Settings:
    default_country: str = "in"
    llm_provider: str = "local"
    llm_model: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    ollama_base_url: str = "http://localhost:11434"
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    serpapi_api_key: str | None = None
    hunter_api_key: str | None = None
