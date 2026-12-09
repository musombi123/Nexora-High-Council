# Nexora High Council — Render deployment runbook

This is a deployment configuration for the standalone NEXORA Interactive Studios High Council platform. It is not connected to RevelaCode or Nexora Foundry's product infrastructure.

## Render resources

The root `render.yaml` Blueprint defines:

- `nexora-high-council-web`: React/Vite static site.
- `nexora-high-council-api`: FastAPI web service.
- `nexora-high-council-db`: managed PostgreSQL database.
- `nexora-high-council-automation`: a 15-minute cron job that calls the authenticated automation endpoint.

The API and database are placed in Singapore to keep them in one Render region. The frontend uses the API's Render hostname. The initial URLs are:

- Frontend: `https://nexora-high-council-web.onrender.com`
- API: `https://nexora-high-council-api.onrender.com`

These hostnames depend on the Render service names being available. If Render assigns different hostnames, update `VITE_API_BASE_URL` and `ALLOWED_ORIGINS` in the Render Dashboard and redeploy the frontend/API.

## Before creating the Blueprint

1. Confirm the GitHub repository is `musombi123/Nexora-High-Council` and the deployment branch is `main`.
2. Review the paid API, cron and PostgreSQL plans and the workspace's current prices. Do not apply the Blueprint until the expected monthly spend is acceptable.
3. Create a secure, unique Chair bootstrap secret and a separate automation job token. Use a password manager or a cryptographically secure generator; do not commit either value.
4. In Render, create a new Blueprint Instance from this repository and review every resource before applying it.
5. Enter the two prompted secrets when Render requests them. Keep the same `AUTOMATION_JOB_TOKEN` value on the API and cron services.
6. Wait for the database and API to become healthy before relying on the frontend.

## Database and migrations

The API's paid web service runs `alembic upgrade head` as its pre-deploy command. The application refuses to start if the Alembic version table is missing. Do not run `create_all` against production.

For an existing database, take a backup and verify that it can be restored before applying the baseline migration. This baseline supports fresh databases and the documented earlier `create_all` schema; it does not repair arbitrary manual schema drift.

## Required environment

API service:

- `DATABASE_URL`: supplied by the Render PostgreSQL resource.
- `COOKIE_SECURE=true`.
- `ALLOWED_ORIGINS`: exact deployed frontend origin, with no trailing slash.
- `CHAIR_BOOTSTRAP_TOKEN`: one-time high-entropy secret.
- `AUTOMATION_JOB_TOKEN`: separate high-entropy scheduler credential.
- `SESSION_TTL_HOURS=24`.
- `REMINDER_WINDOW_HOURS=24`.

Static site:

- `VITE_API_BASE_URL`: exact HTTPS API origin.

Cron service:

- `API_BASE_URL`: exact HTTPS API origin.
- `AUTOMATION_JOB_TOKEN`: exactly the same secret configured on the API.

After the intended Chair account has signed in and the one-time bootstrap endpoint has succeeded, remove `CHAIR_BOOTSTRAP_TOKEN` from the API environment and redeploy. Never share the bootstrap token with members.

## First-live verification checklist

- [ ] API `/health` returns HTTP 200.
- [ ] API OpenAPI page is reachable only as intended; consider restricting or disabling it before broad public exposure.
- [ ] Alembic reports the expected head revision.
- [ ] A new applicant can register and receives applicant status only.
- [ ] Login, session cookie, authenticated `/me`, and logout work across the separate frontend/API origins.
- [ ] A non-Chair cannot access Chair-only endpoints.
- [ ] Chair bootstrap succeeds once, then the bootstrap secret is removed.
- [ ] Six protected permanent seats are present and cannot be deleted through the public interface.
- [ ] A cron run appears in the automation execution history and is idempotent.
- [ ] WhatsApp remains a manual, prepared-not-sent handoff.
- [ ] PostgreSQL backup and restore have been tested.

## Security gate — do not mistake deployment for production approval

The repository's documented security backlog still includes email verification, password reset, login throttling, privileged two-factor authentication, and a complete CSRF defence. Before inviting the public or storing sensitive organisational records, complete and test these controls, review access to evidence and audit records, and confirm the organisation's privacy/retention policy.

The Render Blueprint is infrastructure-as-code preparation. It does not create a Render account, accept paid resources, configure account secrets, prove a backup, or deploy the application by itself.
