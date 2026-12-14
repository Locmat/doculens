"""Runtime settings loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _resolve_default_corpus_path() -> Path:
    """Locate corpus both inside Docker (/app/data) and in repo tree (backend/../data)."""
    here = Path(__file__).resolve()
    for base in (here.parents[1], here.parents[2]):
        candidate = base / "data" / "corpus" / "normativa_chile.json"
        if candidate.is_file():
            return candidate
    return here.parents[1] / "data" / "corpus" / "normativa_chile.json"


DEFAULT_CORPUS_PATH = _resolve_default_corpus_path()


class Settings(BaseSettings):
    """Configuration for DocuLens API and ETL pipeline."""

    model_config = SettingsConfigDict(env_prefix="DOCULENS_", extra="ignore")

    database_url: str = "postgresql+psycopg://doculens:doculens@localhost:5432/doculens"
    corpus_path: str = str(DEFAULT_CORPUS_PATH)
    auto_seed: bool = True

    @property
    def resolved_database_url(self) -> str:
        """Allow DATABASE_URL or TEST_DATABASE_URL overrides cleanly."""
        return (
            os.getenv("DATABASE_URL")
            or os.getenv("TEST_DATABASE_URL")
            or self.database_url
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
