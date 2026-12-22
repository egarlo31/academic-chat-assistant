import logging
from pathlib import Path
from typing import Optional

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Proveedor de generación: groq (externo) | local (llama.cpp) | fake (tests/E2E)
    llm_provider: str = "groq"
    # LLM local (llama.cpp server, OpenAI-compatible; sin claves ni fallback)
    local_llm_base_url: str = "http://llm:8080"
    local_llm_model: str = "local"
    local_llm_timeout_seconds: float = Field(default=120.0, gt=0)
    local_llm_max_tokens: int = Field(default=800, gt=0)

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
    pg_vector_collection: str = "tutor_c_hf_v15"
    rag_top_k: int = Field(default=3, gt=0)
    # 0.0 = sin umbral: la abstención solo actúa sin evidencia recuperada.
    # Un umbral mayor filtra chunks por score antes de llamar al LLM.
    rag_min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    # Pool de candidatos del híbrido dense+BM25 (RRF k=10, ver configuración final).
    rag_candidate_pool: int = Field(default=50, gt=0)
    rag_rrf_k: int = Field(default=10, gt=0)
    # Presupuesto de contexto conversacional e historial (caracteres).
    history_max_messages: int = Field(default=20, gt=0)
    history_max_chars: int = Field(default=12000, gt=0)
    context_max_chars: int = Field(default=6000, gt=0)
    # Seguridad perimetral (desactivadas si vacías/0).
    # Servicio aislado de diagnóstico C (opcional; vacío = desactivado)
    c_diagnostics_url: str = ""
    cors_allow_origins: str = ""
    rate_limit_per_minute: int = Field(default=0, ge=0)

    # Embeddings (proveedor por defecto: Hugging Face ONNX, sin servicios del host)
    embedding_provider: str = "huggingface"
    hf_embedding_model: str = "nomic-ai/nomic-embed-text-v1.5"
    # Revisión fijada del modelo (commit en Hugging Face); no usar "main".
    hf_embedding_revision: str = "e9b6763023c676ca8431644204f50c2b100d9aab"
    hf_embedding_dimension: int = Field(default=768, gt=0)
    hf_cache_dir: str = "/cache/huggingface"
    embedding_batch_size: int = Field(default=32, gt=0)

    # Ollama Embeddings (proveedor opcional, histórico; no necesario en Docker)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_embedding_model: str = "nomic-embed-text"
    # nomic-embed-text produce 768 dimensiones; configurable para otros modelos.
    ollama_embedding_dimension: int = Field(default=768, gt=0)

    @field_validator(
        "groq_model",
        "llm_provider",
        "local_llm_base_url",
        "local_llm_model",
        "postgres_user",
        "postgres_host",
        "postgres_db",
        "pg_vector_collection",
        "ollama_base_url",
        "ollama_embedding_model",
        "embedding_provider",
        "hf_embedding_model",
        "hf_embedding_revision",
        "hf_cache_dir",
    )
    @classmethod
    def _validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El parámetro de configuración no puede estar vacío.")
        return cleaned

    def require_groq_api_key(self) -> str:
        if not self.groq_api_key or not self.groq_api_key.get_secret_value().strip():
            raise ValueError("Falta configurar GROQ_API_KEY en el archivo .env")
        return self.groq_api_key.get_secret_value().strip()

    def require_postgres_password(self) -> str:
        if not self.postgres_password or not self.postgres_password.get_secret_value().strip():
            raise ValueError("Falta configurar POSTGRES_PASSWORD en el archivo .env")
        return self.postgres_password.get_secret_value()

    @property
    def effective_embedding_model(self) -> str:
        """Identificador del modelo activo (con revisión en Hugging Face)."""
        if self.embedding_provider.strip().lower() == "ollama":
            return self.ollama_embedding_model
        return f"{self.hf_embedding_model}@{self.hf_embedding_revision}"

    @property
    def effective_embedding_dimension(self) -> int:
        if self.embedding_provider.strip().lower() == "ollama":
            return self.ollama_embedding_dimension
        return self.hf_embedding_dimension

    def resolve_collection_name(self) -> str:
        """Colección activa según el espacio vectorial del proveedor.

        `tutor_c` es la colección histórica de Ollama: con el proveedor
        Hugging Face se redirige a la colección nueva para no mezclar
        espacios vectoriales ni sobrescribir el índice histórico.
        """
        if self.embedding_provider.strip().lower() != "ollama" and (
            self.pg_vector_collection.strip() == "tutor_c"
        ):
            return "tutor_c_hf_v15"
        return self.pg_vector_collection.strip()

    def build_db_url(self, driver: str) -> str:
        password = self.require_postgres_password()
        return URL.create(
            drivername=driver,
            username=self.postgres_user,
            password=password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)


class RedactingFormatter(logging.Formatter):
    """Enmascara secretos activos en el mensaje formateado, argumentos y tracebacks."""

    def __init__(self, base: Optional[logging.Formatter], secrets: list[str]):
        super().__init__()
        self.base = base or logging.Formatter("%(levelname)s:%(name)s:%(message)s")
        self.secrets = [s for s in secrets if s]

    def format(self, record: logging.LogRecord) -> str:
        text = self.base.format(record)
        for secret in self.secrets:
            text = text.replace(secret, "***")
        return text


def install_log_redaction(cfg: Settings) -> None:
    secrets = [
        secret.get_secret_value()
        for secret in (cfg.groq_api_key, cfg.postgres_password)
        if secret and secret.get_secret_value()
    ]
    for logger_name in ("", "uvicorn", "uvicorn.error", "uvicorn.access"):
        target_logger = logging.getLogger(logger_name)
        for handler in target_logger.handlers:
            if isinstance(handler.formatter, RedactingFormatter):
                handler.formatter.secrets = secrets
            else:
                handler.setFormatter(RedactingFormatter(handler.formatter, secrets))


settings = Settings()


def get_groq_api_key() -> str:
    return settings.require_groq_api_key()


LLM_PROVIDER = settings.llm_provider.strip().lower()
LOCAL_LLM_BASE_URL = settings.local_llm_base_url
LOCAL_LLM_MODEL = settings.local_llm_model
LOCAL_LLM_TIMEOUT_SECONDS = settings.local_llm_timeout_seconds
LOCAL_LLM_MAX_TOKENS = settings.local_llm_max_tokens
GROQ_MODEL = settings.groq_model
GROQ_TIMEOUT_SECONDS = settings.groq_timeout_seconds
GROQ_MAX_RETRIES = settings.groq_max_retries

POSTGRES_HOST = settings.postgres_host
POSTGRES_PORT = settings.postgres_port
POSTGRES_DB = settings.postgres_db
POSTGRES_USER = settings.postgres_user


def build_db_url(driver: str) -> str:
    return settings.build_db_url(driver)


def get_database_url_sync() -> str:
    return settings.build_db_url("postgresql+psycopg")


def get_database_url_async() -> str:
    return settings.build_db_url("postgresql+psycopg_async")


PG_VECTOR_COLLECTION = settings.resolve_collection_name()
EMBEDDING_PROVIDER = settings.embedding_provider.strip().lower()
EMBEDDING_MODEL = settings.effective_embedding_model
EMBEDDING_DIMENSION = settings.effective_embedding_dimension
RAG_TOP_K = settings.rag_top_k
RAG_MIN_SCORE = settings.rag_min_score
RAG_CANDIDATE_POOL = settings.rag_candidate_pool
RAG_RRF_K = settings.rag_rrf_k
HISTORY_MAX_MESSAGES = settings.history_max_messages
HISTORY_MAX_CHARS = settings.history_max_chars
CONTEXT_MAX_CHARS = settings.context_max_chars

OLLAMA_BASE_URL = settings.ollama_base_url
OLLAMA_EMBEDDING_MODEL = settings.ollama_embedding_model
OLLAMA_EMBEDDING_DIMENSION = settings.ollama_embedding_dimension