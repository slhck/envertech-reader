# --- Stage 1: build the React frontend --------------------------------------
FROM node:20-alpine AS frontend
WORKDIR /build

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

# --- Stage 2: Python backend + bundled frontend ------------------------------
FROM python:3.12-slim
WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY --from=frontend /build/dist /app/static

ENV STATIC_DIR=/app/static \
    DB_PATH=/data/envertech.db \
    LISTEN_PORT=48889

EXPOSE 48889

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${LISTEN_PORT}"]
