from pydantic import BaseModel, Field, field_validator

class ChatRequest(BaseModel):
    """Petición del estudiante."""
    
    message: str = Field(
        min_length=1, 
        max_length=4000,
        description="Pregunta del estudiante."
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


class ChatResponse(BaseModel):
    """Respuesta del asistente junto con sus fuentes."""

    answer: str
    sources: list[SourceOut] = Field(default_factory=list)