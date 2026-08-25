from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings

_PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "Enterprise RAG"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8000

    # MinerU
    mineru_api_base: str = Field(
        default="http://localhost:8888", alias="MINERU_API_BASE"
    )
    mineru_api_key: str = Field(default="", alias="MINERU_API_KEY")

    model_config = {
        "env_prefix": "APP_",
        "env_file": str(_PROJECT_ROOT / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
        "populate_by_name": True,
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()
