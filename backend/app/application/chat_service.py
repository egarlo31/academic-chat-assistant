from dataclasses import dataclass

from app.config.settings import RAG_TOP_K
from app.llm.base import LLMProvider
from app.rag.retriever import DocumentRetriever, RetrievedChunk


@dataclass(frozen=True)
class AskResult:
    """Resultado de una consulta: respuesta y fragmentos usados como contexto."""

    answer: str
    sources: list[RetrievedChunk]


class ChatService:
    """Coordina el caso de uso de conversación académica inyectando contexto RAG."""

    def __init__(
        self,
        llm_provider: LLMProvider,
        retriever: DocumentRetriever,
    ) -> None:
        """Inicializa el servicio con sus dependencias externas.

        Args:
            llm_provider: Proveedor encargado de generar la respuesta.
            retriever: Implementación de ``DocumentRetriever`` usada para
                recuperar el contexto documental.
        """
        self._llm_provider = llm_provider
        self._retriever = retriever

    async def ask(self, message: str) -> AskResult:
        """Responde una consulta usando el contexto documental recuperado.

        Args:
            message: Pregunta del estudiante.

        Returns:
            ``AskResult`` con la respuesta del proveedor LLM y los fragmentos
            recuperados, en el mismo orden que entrega el retriever.

        El número máximo de fragmentos recuperados se controla mediante
        ``RAG_TOP_K``.
        """

        # 1. Extraer los fragmentos asíncronamente
        chunks = await self._retriever.retrieve(query=message, limit=RAG_TOP_K)

        # 2. Ensamblar los fragmentos usando el atributo 'text' de tu RetrievedChunk
        contexto_formateado = "\n\n---\n\n".join([chunk.text for chunk in chunks])

        # 3. Construir el prompt estructurado
        messages = [
            {
                "role": "system",
                "content": (
                    "Eres Academic Chat Assistant, un tutor educativo especializado en C/C++. "
                    "Responde a la duda del estudiante basándote ESTRICTAMENTE en el siguiente "
                    "contexto extraído de la documentación oficial. "
                    "Si la respuesta no se encuentra en este contexto, indícalo claramente "
                    "para no desinformar al alumno.\n\n"
                    f"CONTEXTO DOCUMENTAL:\n{contexto_formateado}"
                ),
            },
            {
                "role": "user",
                "content": message,
            },
        ]

        answer = await self._llm_provider.generate(messages)
        return AskResult(answer=answer, sources=chunks)