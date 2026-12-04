import logging
from pathlib import Path
from typing import Optional

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Groq LLM
    groq_api_key: Optional[SecretStr] = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = Field(default=30.0, gt=0)
    groq_max_retries: int = Field(default=3, ge=0)

    # PostgreSQL / PGVector
    postgres_user: str = "postgres"
    postgres_password: Optional[SecretStr] = None
    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "rag_db"
    pg_vector_collection: str = "tutor_c"

    # Ollama Embeddings
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_embedding_model: str = "nomic-embed-text"

    @field_validator("groq_model")
    @classmethod
    def _validate_groq_model(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("GROQ_MODEL no puede estar vacío.")
        return cleaned

    def require_groq_api_key(self) -> str:
        if not self.groq_api_key or not self.groq_api_key.get_secret_value().strip():
            raise ValueError("Falta configurar GROQ_API_KEY en el archivo .env")
        return self.groq_api_key.get_secret_value().strip()

    def require_postgres_password(self) -> str:
        if not self.postgres_password or not self.postgres_password.get_secret_value().strip():
            raise ValueError("Falta configurar POSTGRES_PASSWORD en el archivo .env")
        return self.postgres_password.get_secret_value()


class SensitiveDataFilter(logging.Filter):
    """Enmascara credenciales activas en registros y tracebacks de logging."""

    def __init__(self, cfg: Settings):
        super().__init__()
        self._cfg = cfg

    def _redact(self, text: str) -> str:
        for secret in (self._cfg.groq_api_key, self._cfg.postgres_password):
            if secret:
                raw = secret.get_secret_value()
                if raw:
                    text = text.replace(raw, "***")
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            record.args = tuple(
                self._redact(arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        if record.exc_text:
            record.exc_text = self._redact(record.exc_text)
        return True


settings = Settings()


def get_groq_api_key() -> str:
    return settings.require_groq_api_key()


GROQ_MODEL = settings.groq_model
GROQ_TIMEOUT_SECONDS = settings.groq_timeout_seconds
GROQ_MAX_RETRIES = settings.groq_max_retries