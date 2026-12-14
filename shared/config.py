"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    """Centralized runtime settings for the multi-agent system."""

    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    jsearch_api_key: str = os.getenv("JSEARCH_API_KEY", "")
    jsearch_api_host: str = os.getenv("JSEARCH_API_HOST", "jsearch.p.rapidapi.com")
    adzuna_app_id: str = os.getenv("ADZUNA_APP_ID", "")
    adzuna_app_key: str = os.getenv("ADZUNA_APP_KEY", "")
    upload_dir: Path = PROJECT_ROOT / os.getenv("UPLOAD_DIR", "uploads")
    data_dir: Path = PROJECT_ROOT / os.getenv("DATA_DIR", "data")


settings = Settings()
