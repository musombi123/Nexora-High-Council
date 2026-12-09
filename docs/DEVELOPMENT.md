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

Apply database migrations explicitly before starting the API:

```bash
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

The API refuses to start when the Alembic version table is missing. Do not use SQLAlchemy `create_all` as a production migration strategy.

## Authentication API

- `POST /api/v1/auth/signup`: `full_name`, `email`, `password` (minimum 12 characters), `has_desktop`.
- `POST /api/v1/auth/login`: `email`, `password`.
- `GET /api/v1/auth/me`: current authenticated account.
- `POST /api/v1/auth/logout`: revoke current session.

Signup always assigns applicant status and standing. It cannot appoint a Chair or grant a Council seat. The browser stores the session only in an HttpOnly cookie; frontend requests must use credentials.

For local development, SQLite is used automatically. Set `DATABASE_URL=postgresql+psycopg://...` for PostgreSQL. Set `COOKIE_SECURE=true` when serving over HTTPS. Set `ALLOWED_ORIGINS` to comma-separated exact origins. When deploying the static frontend separately, set `VITE_API_BASE_URL` to the API origin at frontend build time.

## Web

```bash
cd apps/web
npm install
npm run dev
```

The Vite development server proxies `/api` to the local API.

## Security work still required before public launch

Email verification, password reset, login throttling, a complete CSRF defence, privileged 2FA, and production secret management remain required before broad public onboarding. Alembic migrations and the one-time Chair bootstrap flow are implemented.
