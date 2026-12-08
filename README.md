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
- `services/api`: FastAPI service and domain API.
- PostgreSQL: persistent organisational records.
- Redis + worker: scheduled cycle evaluation and notifications.
- Object storage: private evidence uploads.

## Important governance safeguards

Automation must not treat an upload failure or unverified allegation as proven misconduct. A cycle evaluation records its inputs and decision. Members can appeal disputed decisions. Chair actions and automated transitions are audit-logged. Evidence is access-controlled and reports must not contain personal matters.

## Local development

See `docs/DEVELOPMENT.md` for setup. Configuration is provided through environment variables; never commit secrets.

## Status

Foundation scaffold. Production authentication, database migrations, evidence storage, background scheduling, WhatsApp delivery and deployment are not yet implemented.
