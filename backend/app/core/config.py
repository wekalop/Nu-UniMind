"""Application settings.

This is the only module that reads environment variables. Everything else imports
`get_settings()`. When you add a setting here, also add it to every `*.env.example` file.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "dev-only-change-me"
# Source checkout: repo/.env. Docker receives settings through Compose, without a file.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    # App
    app_name: str = "UniMind API"
    app_version: str = "0.1.0"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    log_json: bool = False
    cors_origins: str = "http://localhost:3000"

    # Database
    database_url: str = "postgresql+psycopg://unimind:unimind@localhost:5432/unimind"

    # Auth
    jwt_secret: SecretStr = SecretStr(DEFAULT_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # Admin pages (/admin). One admin account, not a student. An empty password turns it off.
    admin_username: str = "admin"
    admin_password: SecretStr = SecretStr("")

    # Email (SMTP with STARTTLS). Empty SMTP_HOST writes emails to the log instead.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = "UniMind <no-reply@unimind.local>"

    # LLM and embeddings
    llm_provider: str = "gemini"
    llm_model: str = "gemini-2.5-flash"
    llm_api_key: SecretStr = SecretStr("")
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_dim: int = 384

    # Vector DB
    vector_db_url: str = ""
    vector_db_api_key: SecretStr = SecretStr("")
    vector_db_collection: str = "unimind_documents_onnx"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_deployed(self) -> bool:
        return self.app_env in ("staging", "production")

    @model_validator(mode="after")
    def _check_deployed_secrets(self) -> "Settings":
        if self.is_deployed and self.jwt_secret.get_secret_value() == DEFAULT_JWT_SECRET:
            raise ValueError(f"JWT_SECRET must be set to a real secret when APP_ENV={self.app_env}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
