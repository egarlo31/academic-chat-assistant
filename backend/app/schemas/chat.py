from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.config.settings import HISTORY_MAX_MESSAGES


class HistoryMessage(BaseModel):
    """Turno previo de la conversación (Fase 6: contexto conversacional)."""

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El contenido del historial no puede estar vacío.")
        return value


class ChatRequest(BaseModel):
    """Petición del estudiante."""

    message: str = Field(min_length=1, max_length=4000, description="Pregunta del estudiante.")
    history: list[HistoryMessage] = Field(
        default_factory=list,
        max_length=HISTORY_MAX_MESSAGES,
        description="Turnos previos opcionales (compatibilidad: puede omitirse).",
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El mensaje no puede estar vacío.")
        return value


class SourceOut(BaseModel):
    """Fuente documental usada como contexto de la respuesta."""

    title: str
    url: str
    score: float


class CitationOut(BaseModel):
    """Cita verificable `[n]` contra un fragmento recuperado (Fase 5)."""

    n: int
    chunk_id: Optional[str] = None
    title: str
    url: str
    score: float


class ChatResponse(BaseModel):
    """Respuesta del asistente junto con sus fuentes."""

    answer: str
    sources: list[SourceOut] = Field(default_factory=list)
    citations: list[CitationOut] = Field(default_factory=list)
