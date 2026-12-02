FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
RUN pip install -e ".[dev]"

COPY alembic.ini ./
COPY scripts ./scripts
COPY tests ./tests

RUN useradd --create-home appuser
USER appuser

ENV FASTEMBED_CACHE_PATH=/home/appuser/.cache/fastembed
RUN python -c "from app.assistant.vector.service import get_embeddings; get_embeddings()"

EXPOSE 8000

# Apply migrations, then serve.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
