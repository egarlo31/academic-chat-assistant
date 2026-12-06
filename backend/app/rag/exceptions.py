"""Excepciones del subsistema de recuperación de documentos."""


class RetrievalError(Exception):
    """La recuperación de documentos falló (DB caída, embeddings, red...).

    Se distingue de "0 resultados legítimos": un retriever puede devolver
    una lista vacía sin error, pero si el backend falla debe propagar esta
    excepción para que la ruta responda 503 y no una respuesta engañosa.
    """