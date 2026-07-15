from functools import lru_cache
from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    sync_database_url: str | None = None
    database_url: str | None = None
    redis_url: str = "redis://redis:6379/0"
    worker_queue: str = "test-runs"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-1.5-pro"
    jira_base_url: str | None = None
    jira_email: str | None = None
    jira_api_token: str | None = None
    jira_project_key: str | None = None
    artifact_dir: Path = Path("/app/artifacts")
    max_pages: int = 80
    max_depth: int = 4

    @model_validator(mode="after")
    def normalize_sync_database_url(self) -> "Settings":
        if not self.sync_database_url and self.database_url:
            self.sync_database_url = self.database_url
        if isinstance(self.sync_database_url, str):
            if self.sync_database_url.startswith("postgres://"):
                self.sync_database_url = "postgresql+psycopg://" + self.sync_database_url.removeprefix("postgres://")
            elif self.sync_database_url.startswith("postgresql://"):
                self.sync_database_url = "postgresql+psycopg://" + self.sync_database_url.removeprefix("postgresql://")
        if not self.sync_database_url:
            raise ValueError("SYNC_DATABASE_URL or DATABASE_URL is required")
        return self

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.artifact_dir.mkdir(parents=True, exist_ok=True)
    return settings
