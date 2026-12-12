# syntax=docker/dockerfile:1

# ---- 1. build the React app --------------------------------------------------------------------
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 2. runtime: FastAPI serves the API and the built UI from one process -----------------------
FROM python:3.12-slim AS app
ARG WITH_POSTGRES=0
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    APP_ENV=production APP_DATA_DIR=/data FRONTEND_DIST=/app/frontend/dist \
    FORWARDED_ALLOW_IPS=* PORT=8000

RUN useradd --create-home --uid 10001 app && mkdir /data && chown app:app /data
WORKDIR /app/backend

COPY backend/requirements.txt .
RUN pip install -r requirements.txt \
 && if [ "$WITH_POSTGRES" = "1" ]; then pip install "psycopg[binary]==3.2.9"; fi

COPY backend/billdecoder ./billdecoder
COPY backend/server ./server
COPY backend/demo ./demo
COPY --from=web /web/dist /app/frontend/dist

USER app
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os,urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/api/health', timeout=4)"

# One process on purpose: the job queue and rate limiter live in memory (see docs/DEPLOY.md before scaling out).
CMD ["sh", "-c", "exec uvicorn --factory server.main:create_default_app --host 0.0.0.0 --port ${PORT} --proxy-headers"]
