FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/cache/huggingface \
    HF_HUB_DISABLE_TELEMETRY=1 \
    EMBEDDING_CACHE_DIR=/cache/huggingface

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/main.py ./main.py
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY scripts/fetch_demo_corpus.py ./scripts/fetch_demo_corpus.py
COPY data/manifests ./data/manifests

RUN mkdir -p /cache/huggingface && useradd --create-home appuser && \
    chown -R appuser:appuser /app /cache
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
