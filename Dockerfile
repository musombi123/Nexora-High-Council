# Build the React frontend independently, then package it with the FastAPI app.
FROM node:22-bookworm-slim AS frontend-build
WORKDIR /src/apps/web
COPY apps/web/package*.json ./
RUN npm install
COPY apps/web/ ./
RUN npm run build

FROM python:3.11-slim AS runtime
WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
COPY services/api/pyproject.toml ./pyproject.toml
COPY services/api/app ./app
COPY services/api/alembic ./alembic
COPY services/api/alembic.ini ./alembic.ini
RUN python -m pip install --no-cache-dir .
COPY --from=frontend-build /src/apps/web/dist ./app/static
EXPOSE 10000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
