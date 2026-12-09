# Nexora High Council — single-website Render deployment

This deploys one public website for the standalone NEXORA Interactive Studios High Council platform. The React/Vite frontend and FastAPI backend are packaged into **one Render web service and one origin**. The browser loads the website and calls its API through the same hostname. There is no separate frontend service or second public website URL.

This platform is independent of RevelaCode and Nexora Foundry product infrastructure.

## Deployment topology

The root `render.yaml` creates exactly one resource:

- `nexora-high-council`: one free Render Docker web service.

The multi-stage `Dockerfile` builds `apps/web` using Node 22, builds the FastAPI Python image, and copies the compiled frontend into `services/api/app/static`. FastAPI serves the frontend at `/` and the existing API routes under `/api/v1`. Frontend API requests use relative paths, so no cross-origin API hostname or CORS configuration is required for the deployed site.

PostgreSQL is external to Render. Create a **dedicated Neon Free project** for High Council and use its PostgreSQL connection string as `DATABASE_URL`. Do not reuse the Nexora Foundry project or any RevelaCode database. Use TLS (`sslmode=require`).

Render Free PostgreSQL is excluded because it expires after 30 days. Render Cron is excluded because cron jobs do not have a free compute tier.

## Free-tier operational limits

- The free web service sleeps after 15 minutes without inbound traffic; its first request after sleep can take about a minute.
- Free web services have ephemeral filesystems. Never store Council records, sessions, uploads or SQLite databases on the Render filesystem.
- Render grants 750 free instance-hours per workspace per month. Free services in the workspace share that allowance; existing services may consume part of it.
- Free services can restart and do not provide production-grade availability.
- Neon Free has storage, compute and egress limits, and a limited restore window. Monitor usage and arrange independent logical exports if the records become important.
- This is a controlled development/pilot deployment, not a high-availability or production-approved environment.

## Before applying the Blueprint

1. Confirm repository `musombi123/Nexora-High-Council`, branch `main`.
2. Create a new, dedicated Neon project for High Council. Do not share Nexora Foundry or RevelaCode databases or credentials.
3. Keep the PostgreSQL connection string private.
4. Generate two separate high-entropy secrets: `CHAIR_BOOTSTRAP_TOKEN` and `AUTOMATION_JOB_TOKEN`.
5. Inspect the Render plan. It must contain exactly one free web service and no static site, cron job or managed database.
6. Supply `DATABASE_URL`, `CHAIR_BOOTSTRAP_TOKEN`, and `AUTOMATION_JOB_TOKEN` through Render's secret prompts. Never commit these values.

## Database and migrations

The container starts with:

```sh
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000}
```

Migrations run before each API process starts. Migrations must remain repeatable and reviewed. The application refuses to start if the Alembic version table is missing. Do not use `create_all` against the database.

For any existing database, take a logical export and verify a restore before applying migrations. The baseline migration supports fresh databases and the documented earlier schema; it does not repair arbitrary manual schema drift.

## Required environment

- `DATABASE_URL`: dedicated Neon PostgreSQL connection string with TLS.
- `COOKIE_SECURE=true`.
- `SESSION_TTL_HOURS=24`.
- `REMINDER_WINDOW_HOURS=24`.
- `CHAIR_BOOTSTRAP_TOKEN`: one-time high-entropy secret.
- `AUTOMATION_JOB_TOKEN`: separate high-entropy scheduler credential.

The frontend uses same-origin relative API requests; no `VITE_API_BASE_URL` or separate frontend origin is needed.

After the intended Chair account has signed in and the one-time bootstrap endpoint has succeeded, remove `CHAIR_BOOTSTRAP_TOKEN` from the service environment. Never share the bootstrap token with members.

## Automation on the free tier

There is no Render Cron resource in this free deployment. The Chair's manual `run-now` action remains available. The token-protected scheduler endpoint and `scripts/run_automation.py` can be called by a separately configured scheduler that supports HTTPS requests and custom headers. Do not claim periodic execution until that scheduler is configured and a successful run is visible in execution history.

## First-live verification checklist

- [ ] The single website root `/` serves the React application.
- [ ] API `/health` returns HTTP 200 after a cold start.
- [ ] Frontend authentication calls the same origin under `/api/v1`.
- [ ] Alembic reports the expected head revision.
- [ ] Database records persist across API restarts and redeploys.
- [ ] New accounts register as applicants only.
- [ ] Login, secure session cookie, authenticated `/me`, and logout work.
- [ ] Non-Chair accounts cannot access Chair-only endpoints.
- [ ] Chair bootstrap succeeds once, then its secret is removed.
- [ ] Six protected permanent Council seats remain present.
- [ ] Manual automation run is recorded and idempotent.
- [ ] WhatsApp remains a manual, prepared-not-sent handoff.
- [ ] Database export and restore have been tested.

## Security gate

The documented security backlog still includes email verification, password reset, login throttling, privileged two-factor authentication, and complete CSRF defence. Before public onboarding or sensitive organisational records, complete and test these controls, review evidence/audit access, and approve the organisation's privacy and retention policy.

Free-tier hosting has cold starts, constrained database resources, and no managed high-availability guarantee. Treat it as a controlled pilot until backup and recovery have been independently tested.
