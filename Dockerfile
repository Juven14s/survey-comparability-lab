FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PAIRS_PATH=/app/data/processed/pairs.jsonl

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY data/processed ./data/processed
COPY scripts/rebuild_corpus.py ./scripts/rebuild_corpus.py
RUN pip install --no-cache-dir . \
    && if [ ! -s "$PAIRS_PATH" ]; then python scripts/rebuild_corpus.py --download; fi \
    && python -m survey_guard.cli validate

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)"
CMD ["uvicorn", "survey_guard.api:app", "--host", "0.0.0.0", "--port", "8000"]

