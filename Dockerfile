FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WORKSPACE_ROOT=/app \
    DATABASE_URL=sqlite:////app/data/forge.db \
    RUNS_DIR=/app/data/runs \
    DRAFTS_DIR=/app/data/drafts

WORKDIR /app

# Create non-root execution user
RUN groupadd -r forgeai && useradd -r -g forgeai forgeai

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY forge ./forge
COPY scripts ./scripts
COPY artifacts/demonstrations ./artifacts/demonstrations

RUN pip install --no-cache-dir --no-deps -e . && \
    mkdir -p /app/data /app/data/runs /app/data/drafts /app/artifacts/runs /app/artifacts/drafts && \
    chown -R forgeai:forgeai /app

USER forgeai

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["uvicorn", "forge.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
