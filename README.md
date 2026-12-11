# IDEVANCE Institute — High Council

Independent organisational governance website for IDEVANCE Institute. The platform is separate from Nexora / Procedural Game Foundry product and is not a multi-organisation SaaS.

## Product scope

- One organisation boundary: IDEVANCE Institute.
- Five organisational levels: one Chairperson; six protected permanent council seats; centrally approved specialist seats; branch/unit leadership; members and contributors.
- Exactly six permanent seat definitions: Engine, Gameplay, Art / World, AI / NPC, Platform and Research.
- Specialist seats are dynamic records governed by central approval and an append-only organisational register.
- Authenticated contributor reporting and self-only report access; reports inherit a permanent seat only from an active Chair-appointed seat record.
- One-time environment-secret Chairperson bootstrap, Chair-only permanent-seat appointments/vacancies and append-only register events.

- Chair-controlled specialist-seat appointments for existing approved members, with one active occupant per specialist seat and per person, vacancy history and a read-only member assignment view. Specialist appointments do not grant Council-wide or Chair authority.
- Chair-only report review, append-only review decisions, Council-wide briefs from accepted/verified reports, separate Chair brief approval and manual WhatsApp click-to-send hand-off are implemented.
- Durable manual WhatsApp hand-off outbox records are implemented; the user must review and tap Send in WhatsApp. Automated dispatch and delivery receipts are intentionally not used.
- WhatsApp is a user-controlled click-to-send channel, not the system of record. No Meta API or unofficial automation is used.
- Six-day accountability cycles, evidence review, warnings, appeals and audited membership transitions are planned; they are not yet production workflows.

The six permanent seats are protected. The exact specialist-seat catalogue, individual office duties, appointment rules and tenure remain subject to further organisational design and are not hard-coded as settled policy.

## Architecture

- `apps/web`: React + TypeScript responsive web application for phones, tablets and desktops. All authenticated dashboards share the same route model and adapt navigation and content layout to the available viewport.
- `services/api`: FastAPI service, SQLAlchemy persistence and secure account/session endpoints. Set `NEXORA_APP_URL` to the standalone Nexora product URL; the public website reads it from the non-secret `/api/v1/public/config` endpoint at runtime.
- PostgreSQL is intended for deployment; SQLite is the zero-configuration local default.
- Target architecture: durable database outbox and background worker for report aggregation, cycle evaluation, reminders and messaging; implementation is in progress.
- Private object storage for evidence uploads.
- WhatsApp provider adapter configured through environment variables; deployment provider is not selected.

## Account security foundation

Signup creates an applicant account only. Public signup cannot assign Chair, Council, Commoner or Observer privileges. Passwords are Argon2-hashed; sessions use random opaque tokens whose SHA-256 digests are stored server-side, delivered in HttpOnly cookies, and revoked on logout. Account endpoints are `POST /api/v1/auth/signup`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout` and `GET /api/v1/auth/me`.

Set `COOKIE_SECURE=true` behind HTTPS. Configure `ALLOWED_ORIGINS` with exact trusted frontend origins. The current initial schema bootstrap uses SQLAlchemy `create_all`; introduce and apply Alembic migrations before production schema changes. The initial Chair is established once through `CHAIR_BOOTSTRAP_TOKEN` after the intended account signs in. Remove the secret from the environment after successful bootstrap. Chair appointments are database-authorised and audited. Email verification, password reset, privileged 2FA and rate limiting remain pending.

## Governance and automation safeguards

Automation must not treat an upload failure or unverified allegation as proven misconduct. A cycle evaluation records its inputs and decision. Members can appeal disputed decisions. Chair actions and automated transitions are audit-logged. Evidence is access-controlled and reports must not contain personal matters. Council briefs distinguish reported facts from verified findings. WhatsApp delivery requires explicit approval and never replaces the authoritative Council feed.

## Local development

See `docs/DEVELOPMENT.md`. Copy `services/api/.env.example` to `services/api/.env` and never commit populated environment files.


Specialist-seat governance: proposals, Chair approval, rename/merge/retirement and append-only organisational register controls are implemented on the specialist-seat governance workstream. See the governance reporting documentation for the lifecycle and safeguards.

- Versioned specialist-seat mandate proposals and central approval, including remit, deliverables, reporting, authority boundaries and success measures. Mandates are documentary policy records and do not automatically grant software permissions.


### Reporting cycles and accountability monitoring

The Chair can open controlled reporting cycles, link assignments and member reports to an open cycle, monitor overdue and blocked work from recorded dates and statuses, and close a cycle with an auditable count snapshot. These are request-driven operational metrics, not automated performance ratings or scheduled reminders. See `docs/REPORTING_AND_WHATSAPP_AUTOMATION.md`.


### Automated notifications and escalation

The automation foundation provides an externally scheduled, token-protected job endpoint, idempotent in-app deadline reminders, overdue alerts and blocked-work escalations. Members receive their own notification inbox; overdue and blocked alerts also reach the Chair. The Chair can prepare a seven-day operational alert digest for manual WhatsApp hand-off. The job is not self-scheduling: configure an external cron/scheduler to call `POST /api/v1/automation/run` with `X-Automation-Job-Token`. No email, SMS or automatic WhatsApp sending is claimed. See section 13 of `docs/REPORTING_AND_WHATSAPP_AUTOMATION.md`.


### Automation control plane and database migrations

The automation control centre supports member-level in-app notification preferences, Chair-controlled global escalation policy, manual Chair evaluation and auditable scheduler execution history. The external scheduler continues to call `POST /api/v1/automation/run`; Chair manual runs use `POST /api/v1/automation/run-now`. No in-process scheduler, email, SMS or automatic WhatsApp delivery is enabled.

Database schema changes are managed through Alembic. From `services/api`, install dependencies and run `alembic upgrade head` before starting the API. API startup now refuses to run against a database without an Alembic version table. Back up valuable databases before the baseline migration. See section 14 of `docs/REPORTING_AND_WHATSAPP_AUTOMATION.md`.


## Canonical visual identity

The IDEVANCE Institute identity assets are stored in the web application public directory:

- `apps/web/public/idevance-institute-logo.svg` — IDEVANCE Institute master logo and wordmark.
- `apps/web/public/idevance-high-council-seal.svg` — official IDEVANCE High Council seal.
- `apps/web/public/Nexora-High-Council-Official-Notice.md` — official IDEVANCE formation notice, reference IDV/HC/001/2026.

The public website presents the five organisational levels with distinct icons and the six protected permanent High Council portfolios with separate icons. The official notice is published in the public governance section. Treat the IDEVANCE master logo and seal as fixed institutional assets; Nexora remains a distinct product identity.
