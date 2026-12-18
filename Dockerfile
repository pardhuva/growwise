# One image holds the API and the built frontend. See backend/app/server.py.

FROM node:22-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /frontend/dist ./frontend
RUN useradd --no-create-home growwise
USER growwise
ENV APP_ENV=production FRONTEND_DIST=/app/frontend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD \
  ["python", "-c", "import os, urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8000\")}/api/health/ready', timeout=4)"]
# One process on purpose: login limits are counted in its memory. The access
# log is off because the app writes its own, without private values. Proxy IPs
# are verified inside the app (`TRUSTED_PROXY_IPS`), and migrations/seeding run
# idempotently before startup because Render Free has no preDeployCommand.
CMD ["sh", "-c", "DATABASE_URL=\"${DIRECT_DATABASE_URL:-$DATABASE_URL}\" python -m alembic upgrade head && DATABASE_URL=\"${DIRECT_DATABASE_URL:-$DATABASE_URL}\" python -m app.db.seed_assessment_catalog && exec uvicorn app.server:server --host 0.0.0.0 --port \"${PORT:-8000}\" --no-access-log"]
