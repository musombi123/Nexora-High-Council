# Development Guide

## Prerequisites

- Python 3.11+
- Node.js 22+
- PostgreSQL 15 for deployment-like local testing (SQLite is the default local fallback)

## API

```bash
cd services/api
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

The API creates missing tables on startup for this early phase. This is not a migration strategy: add and apply Alembic migrations before evolving a deployed schema.

## Authentication API

- `POST /api/v1/auth/signup`: `full_name`, `email`, `password` (minimum 12 characters), `has_desktop`.
- `POST /api/v1/auth/login`: `email`, `password`.
- `GET /api/v1/auth/me`: current authenticated account.
- `POST /api/v1/auth/logout`: revoke current session.

Signup always assigns applicant status and standing. It cannot appoint a Chair or grant a Council seat. The browser stores the session only in an HttpOnly cookie; frontend requests must use credentials.

For local development, SQLite is used automatically. Set `DATABASE_URL=postgresql+psycopg://...` for PostgreSQL. Set `COOKIE_SECURE=true` only when serving over HTTPS. Set `ALLOWED_ORIGINS` to comma-separated exact origins.

## Web

```bash
cd apps/web
npm install
npm run dev
```

The Vite development server proxies `/api` to the local API.

## Security work still required before public launch

Email verification, password reset, login throttling, CSRF strategy for cross-site deployments, privileged 2FA, Chair bootstrap/invitation, Alembic migrations, audit events, and production secret management.
