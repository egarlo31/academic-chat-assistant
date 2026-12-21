import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.application.chat_service import ChatService
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.rag.exceptions import RetrievalError
from app.schemas.chat import ChatRequest, ChatResponse, CitationOut, SourceOut

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["chat"])


def get_chat_service(request: Request) -> ChatService:
    """Entrega el ``ChatService`` creado en el arranque de la aplicación.

    Raises:
        HTTPException: 503 si el servicio no está disponible.
    """
    service = getattr(request.app.state, "chat_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de chat no está disponible.",
        )
    return service


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    """Responde la pregunta del estudiante e incluye las fuentes consultadas."""
    try:
        result = await service.ask(payload.message, history=payload.history)
    except LLMRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="El asistente está ocupado. Intenta de nuevo más tarde.",
        ) from exc
    except LLMTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="El modelo tardó demasiado en responder.",
        ) from exc
    except LLMConfigurationError as exc:
        logger.error("El proveedor LLM está mal configurado.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El asistente no está configurado correctamente.",
        ) from exc
    except LLMProviderError as exc:
        logger.warning("Falló la generación mediante el proveedor LLM.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No fue posible obtener una respuesta del asistente.",
        ) from exc
    except RetrievalError as exc:
        logger.warning("Falló la recuperación del contexto documental.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible consultar la documentación. Intenta más tarde.",
        ) from exc

    return ChatResponse(
        answer=result.answer,
        sources=[
            SourceOut(title=chunk.title, url=chunk.source_url, score=chunk.score)
            for chunk in result.sources
        ],
        citations=[
            CitationOut(
                n=citation.n,
                chunk_id=citation.chunk_id,
                title=citation.title,
                url=citation.url,
                score=citation.score,
            )
            for citation in result.citations
        ],
    )
