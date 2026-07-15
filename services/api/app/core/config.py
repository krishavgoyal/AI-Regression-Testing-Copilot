from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "AI Regression Testing Copilot"
    database_url: str
    redis_url: str = "redis://redis:6379/0"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 1440
    worker_queue: str = "test-runs"
    cors_origins: list[str] | str = ["http://localhost:3000"]
    artifact_dir: Path = Path("/app/artifacts")
    run_worker_in_api: bool = False
    worker_command: str = "python -m app.main"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_async_database_url(cls, v: object) -> object:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return "postgresql+asyncpg://" + v.removeprefix("postgres://")
            if v.startswith("postgresql://"):
                return "postgresql+asyncpg://" + v.removeprefix("postgresql://")
        return v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: object) -> list[str]:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v  # type: ignore[return-value]

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
