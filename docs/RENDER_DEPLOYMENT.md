# Nexora High Council — zero-cost Render deployment runbook

This deployment is for the standalone NEXORA Interactive Studios High Council platform. It is not connected to RevelaCode or Nexora Foundry product infrastructure.

## Free-tier topology

The root `render.yaml` intentionally creates only:

- `nexora-high-council-web`: Render static site (free).
- `nexora-high-council-api`: Render free web service (512 MB RAM; sleeps after 15 minutes without inbound traffic).

PostgreSQL is external to Render. Create a **dedicated Neon Free project** for Nexora High Council and use its pooled or direct PostgreSQL connection string as `DATABASE_URL`. Do not reuse the Nexora Foundry database or any RevelaCode database. The database URL must use TLS (Neon connection strings normally include `sslmode=require`).

Render Free PostgreSQL is deliberately excluded: it expires after 30 days and does not provide backups. Render Cron is also excluded because cron jobs do not have a free compute tier.

Initial Render URLs (subject to availability):

- Frontend: `https://nexora-high-council-web.onrender.com`
- API: `https://nexora-high-council-api.onrender.com`

If Render assigns different hostnames, update `VITE_API_BASE_URL` and `ALLOWED_ORIGINS` and redeploy.

## Free-tier operational limits

- The free API sleeps after 15 minutes of inactivity; its first request after sleep can take about a minute.
- Free web services have ephemeral filesystems. Never store Council records, sessions, uploads or SQLite databases on the Render filesystem.
- Render grants 750 free instance-hours per workspace per month. Multiple free web services share that allowance; this Blueprint has one free API service.
- Free services can restart at any time and do not provide production-grade availability.
- Neon Free currently includes 1 GB storage per project and 100 compute-hours per month; compute scales to zero after inactivity. Monitor storage, compute and egress limits.
- Neon Free's history/restore window is limited; arrange periodic logical exports to a separate safe location if the records become important. Do not represent the free setup as a backed-up production system.
- Static-site bandwidth and build pipeline usage remain subject to workspace allowances.

This is a low-cost development/pilot deployment, not a high-availability or production-approved environment.

## Before creating the Blueprint

1. Confirm repository `musombi123/Nexora-High-Council`, branch `main`.
2. Create a new, dedicated Neon project for High Council in a suitable region. Do not share the Nexora Foundry project or credentials.
3. Copy the PostgreSQL connection string and keep it private.
4. Generate two separate high-entropy secrets: `CHAIR_BOOTSTRAP_TOKEN` and `AUTOMATION_JOB_TOKEN`.
5. Create the Render Blueprint and inspect its planned resources. This free Blueprint should create only the API and static site.
6. Supply `DATABASE_URL`, `CHAIR_BOOTSTRAP_TOKEN`, and `AUTOMATION_JOB_TOKEN` through Render's secret prompts. Never commit these values.

## Database and migrations

Free Render web services do not support a separate pre-deploy command. Therefore the API start command runs:

```sh
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Migrations run before each API process starts. Alembic migrations must remain repeatable and reviewed. The application refuses to start if the Alembic version table is missing. Do not run `create_all` against the database.

For any existing database, take a logical export and verify a restore before applying the baseline migration. This baseline supports fresh databases and the documented earlier `create_all` schema; it does not repair arbitrary manual schema drift.

## Required environment

API service:

- `DATABASE_URL`: dedicated Neon PostgreSQL connection string with TLS.
- `COOKIE_SECURE=true`.
- `ALLOWED_ORIGINS`: exact deployed frontend origin, with no trailing slash.
- `CHAIR_BOOTSTRAP_TOKEN`: one-time high-entropy secret.
- `AUTOMATION_JOB_TOKEN`: separate high-entropy scheduler credential.
- `SESSION_TTL_HOURS=24`.
- `REMINDER_WINDOW_HOURS=24`.

Static site:

- `VITE_API_BASE_URL`: exact HTTPS API origin.

After the intended Chair account has signed in and the one-time bootstrap endpoint has succeeded, remove `CHAIR_BOOTSTRAP_TOKEN` from the API environment. Never share the bootstrap token with members.

## Automation on the free tier

The paid Render Cron resource is intentionally not deployed. The platform still supports the Chair's manual `run-now` action. The token-protected scheduler endpoint and `scripts/run_automation.py` remain available for a separately configured scheduler that supports HTTPS requests and custom headers. No periodic execution should be claimed until that scheduler is configured and a successful run is visible in the execution history.

## First-live verification checklist

- [ ] API `/health` returns HTTP 200 after any cold start.
- [ ] Alembic reports the expected head revision.
- [ ] Database persists across API restarts and redeploys.
- [ ] A new applicant can register and receives applicant status only.
- [ ] Login, session cookie, authenticated `/me`, and logout work across the separate frontend/API origins.
- [ ] A non-Chair cannot access Chair-only endpoints.
- [ ] Chair bootstrap succeeds once, then the bootstrap secret is removed.
- [ ] Six protected permanent seats are present and cannot be deleted through the public interface.
- [ ] Manual automation run is recorded and idempotent.
- [ ] WhatsApp remains a manual, prepared-not-sent handoff.
- [ ] Database export and restore have been tested.

## Security gate — do not mistake deployment for production approval

The repository's documented security backlog still includes email verification, password reset, login throttling, privileged two-factor authentication, and a complete CSRF defence. Before inviting the public or storing sensitive organisational records, complete and test these controls, review access to evidence and audit records, and confirm the organisation's privacy/retention policy.

This free-tier configuration has cold starts, limited database compute/storage, and no managed high-availability guarantee. It is suitable for controlled development and pilot testing, not critical governance records without an independently verified backup and recovery process.
