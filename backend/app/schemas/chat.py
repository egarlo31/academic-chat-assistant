from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El mensaje no puede estar compuesto solo por espacios.")
        return cleaned


class SourceCitation(BaseModel):
    chunk_id: Optional[str] = None
    title: Optional[str] = None
    source: Optional[str] = None
    page: Optional[int] = None
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceCitation] = Field(default_factory=list)