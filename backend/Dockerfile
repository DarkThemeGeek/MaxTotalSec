# One image for the API, the ingestion worker and the scenario scripts.
# Build context is the repo root (see docker-compose.yml), so ai/ and data/ are available.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Dependencies first, so Docker can cache this layer when only code changes.
COPY requirements.txt requirements-ai.txt
COPY backend/requirements.txt requirements-backend.txt
RUN pip install --no-cache-dir -r requirements-ai.txt -r requirements-backend.txt

COPY ai ./ai
COPY data ./data
COPY docs ./docs
COPY backend ./backend
COPY simulator ./simulator
COPY honeypot ./honeypot
