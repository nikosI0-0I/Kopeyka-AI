FROM node:24-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_API_URL=/api
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=10000 FRONTEND_DIST=/app/static
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
COPY deploy/requirements.txt deploy/requirements.txt
RUN pip install --no-cache-dir -r deploy/requirements.txt && useradd --create-home appuser
COPY backend/ backend/
COPY alembic.ini ./
COPY --from=frontend /build/dist ./static
USER appuser
EXPOSE 10000
CMD ["sh", "-c", "python -m alembic upgrade head && exec python -m uvicorn backend.preview:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
