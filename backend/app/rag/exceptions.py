"""Excepciones del subsistema de recuperación de documentos."""


class RetrievalError(Exception):
    """La recuperación de documentos falló (DB caída, embeddings, red...).

    Se distingue de "0 resultados legítimos": un retriever puede devolver
    una lista vacía sin error, pero si el backend falla debe propagar esta
    excepción para que la ruta responda 503 y no una respuesta engañosa.
    """


class IndexIncompatibilityError(RetrievalError):
    """La colección vectórica no coincide con la configuración esperada.

    Se lanza al leer si los metadatos de índice registrados (modelo o
    dimensión de embeddings) no coinciden con la configuración vigente.
    """