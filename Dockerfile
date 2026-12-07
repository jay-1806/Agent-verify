# Multi-stage: build the dashboard, then run FastAPI (serves /api and the built UI).
FROM node:22-bookworm-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY backend ./backend
RUN pip install .
COPY data ./data
COPY --from=frontend /src/frontend/dist ./frontend/dist
ENV AV_REPLAY_MODE=auto
EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.api.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-10000}"]
