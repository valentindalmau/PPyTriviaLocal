from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_prefix="CULTURA_",
        extra="ignore",
    )

    app_name: str = "cultura-local"
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'cultura_local.db').as_posix()}"
    host: str = "127.0.0.1"
    port: int = 8000
    desired_retention: float = Field(default=0.90, ge=0.70, le=0.99)
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    backup_dir: Path = PROJECT_ROOT / "data" / "backups"
    seed_file: Path = PROJECT_ROOT / "seed" / "diagnostic_baseline.json"
    competitive_knowledge_file: Path = (
        PROJECT_ROOT / "seed" / "competitive_knowledge.json"
    )
    competitive_seed_file: Path = PROJECT_ROOT / "seed" / "competitive_baseline.json"
    frontend_dist: Path = PROJECT_ROOT / "frontend" / "dist"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_timeout_seconds: float = Field(default=45.0, ge=2, le=300)
    source_timeout_seconds: float = Field(default=20.0, ge=2, le=120)
    source_cache_hours: int = Field(default=24, ge=1, le=720)
    # La política de bots de Wikimedia rechaza con HTTP 403 cualquier
    # User-Agent sin forma de contacto, así que el valor por defecto incluye
    # una URL del proyecto. Poné la tuya en CULTURA_HTTP_USER_AGENT.
    http_user_agent: str = (
        "cultura-local/1.2.0 (local learning app; "
        "+https://github.com/cultura-local/cultura-local)"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
