# Nexora Systems — High Council

Independent organisational governance website for Nexora Systems. This project is separate from Nexora Game Foundry and is not a multi-organisation SaaS.

## Product scope

- Exactly six permanent council seat definitions.
- One private dashboard per appointed member; the Chair can oversee all seats.
- Laptop eligibility gates technical seats (Engine, Gameplay, Art / World, AI / NPC, Platform).
- Research is the phone-capable Simple Duty seat. Commoners may receive Simple Duty tasks.
- Reports are generated from structured task results and require evidence before submission.
- Council feed accepts generated reports only; no general chat.
- Six-day accountability cycles, evidence review, warnings, appeals and audited membership transitions.
- Chair controls appointments, report verification and manual seat vacancies.

## Architecture

- `apps/web`: React + TypeScript desktop-first web application. Simple Duty is responsive for phones; technical workspaces are desktop-gated.
- `services/api`: FastAPI service, SQLAlchemy persistence and secure account/session endpoints.
- PostgreSQL is the intended deployment database; SQLite is the zero-configuration local default.
- Redis + worker: planned scheduled cycle evaluation and notifications.
- Private object storage: planned evidence uploads.

## Account security foundation

Signup creates an applicant account only. Public signup cannot assign Chair, Council, Commoner or Observer privileges. Passwords are Argon2-hashed; sessions use random opaque tokens whose SHA-256 digests are stored server-side, delivered in HttpOnly cookies, and revoked on logout. Account endpoints are `POST /api/v1/auth/signup`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout` and `GET /api/v1/auth/me`.

Set `COOKIE_SECURE=true` behind HTTPS. Configure `ALLOWED_ORIGINS` with exact trusted frontend origins. The current initial schema bootstrap uses SQLAlchemy `create_all`; introduce and apply Alembic migrations before production schema changes. Email verification, password reset, privileged 2FA, rate limiting and secure Chair bootstrap are not yet implemented.

## Governance safeguards

Automation must not treat an upload failure or unverified allegation as proven misconduct. A cycle evaluation records its inputs and decision. Members can appeal disputed decisions. Chair actions and automated transitions are audit-logged. Evidence is access-controlled and reports must not contain personal matters.

## Local development

See `docs/DEVELOPMENT.md`. Copy `.env.example` to `.env` and never commit populated environment files.
