# Governance Structure, Reporting Automation and WhatsApp Delivery

## Status

This document records the approved structural constraints and the proposed implementation architecture for the Nexora High Council platform. It does not finalise individual office duties, appointment rules, tenure, voting rules or the final specialist-seat catalogue.

## 1. Organisation identity and boundary

The High Council platform serves NEXORA Interactive Studios as one organisation. It is a separate application and repository from Nexora Foundry / Procedural Game Foundry. It is not a multi-tenant SaaS and must not import RevelaCode governance, members, records or permissions.

NEXORA is the studio; Nexora Foundry is its flagship product. Preserve that distinction in product labels and governance records.

## 2. Approved five-level structure

1. **Level 1 — Chairperson:** one central oversight office, separate from the permanent seats.
2. **Level 2 — Permanent Council:** exactly six protected seats: Engine, Gameplay, Art / World, AI / NPC, Platform and Research.
3. **Level 3 — Specialist Seats:** specialist seats attached to one of the six permanent seats. They may be proposed, created, merged, renamed or retired only through a central approval workflow and must be recorded in the organisational register.
4. **Level 4 — Branch and Unit Leadership:** operational coordination of approved branches, units and temporary cross-functional project teams.
5. **Level 5 — Participation:** members, professional contributors, volunteers, researchers, students/trainees, external contributors and observers. Participation status is separate from organisational level and does not itself grant governance authority.

The six permanent seat definitions are application-controlled constitutional records. Their number and identity must not be changed through ordinary specialist-seat administration. A change to a permanent seat requires a formal constitutional amendment workflow, which is not part of the initial specialist-seat feature.

The exact specialist-seat catalogue and individual office duties remain intentionally undecided. Candidate labels must not be seeded as active seats until approved.

## 3. Specialist-seat organisational register

The register must preserve the history of organisational changes rather than overwrite it.

Each specialist-seat record should include:
- Stable identifier and unique code.
- Display name and parent permanent-seat identifier.
- Status: proposed, active, merged or retired.
- Proposal rationale and scope statement.
- Proposer and proposal timestamp.
- Central approver, decision, decision rationale and decision timestamp.
- Effective date and, where applicable, successor specialist-seat reference.
- Immutable audit events for creation, amendment, merge and retirement.

A proposed seat is not active until the central approval action succeeds. Retired seats remain visible in historical records and cannot be assigned new work. Existing reports and assignments retain their original seat references.

## 4. Reporting is the system of record

Members submit reports through authenticated, role-authorised web forms. A report is structured around:
- Reporting member and their current authorised seat/branch.
- Assigned task or reporting period.
- Outcome: completed, blocked, needs attention or failed.
- Factual summary and detailed observations.
- Evidence attachments or approved evidence references.
- Relevant project, issue or decision references.
- Submission timestamp and reporting-cycle identifier.

The API validates membership, assignment, report completeness, evidence type/size, ownership and access before accepting a report. Evidence remains private and access-controlled. Reports are immutable after submission; corrections create linked follow-up records.

No report is treated as proof merely because a user uploaded a file. Verification state and reviewer decisions must be explicit.

## 5. Automated report preparation

After an accepted report is committed, the application emits a durable reporting event. A background worker:
1. Loads the accepted report and permitted supporting evidence metadata.
2. Validates that the report is not withdrawn, duplicated or superseded.
3. Groups reports by reporting cycle, permanent seat, specialist seat and urgency.
4. Produces a consistent Council Brief containing an executive summary, seat-by-seat updates, completed work, blockers, risks, evidence references, decisions requested and overdue items.
5. Records which report IDs and source revisions were included.
6. Saves a versioned, immutable brief snapshot and places a delivery item in the outbox.

The system must not invent conclusions, upgrade allegations into facts or silently discard dissenting/failed results. Briefs distinguish member-reported facts, verified findings, reviewer comments and system-generated summaries. AI-generated summaries, if introduced later, remain clearly labelled and traceable to source reports.

## 6. Council review and WhatsApp delivery

The Council Brief is prepared automatically. The Council feed remains the authoritative record; WhatsApp is a notification and distribution channel, not the database of record.

Initial safe delivery lifecycle:
- prepared
- awaiting_approval
- approved
- queued
- sending
- sent
- delivered (only when provider webhook confirms)
- failed / retry_scheduled / dead_letter

A central authorised reviewer approves the brief for external delivery. The system then sends it through a provider adapter, records provider message IDs, retries transient failures with bounded exponential backoff, prevents duplicate sends with an idempotency key and processes delivery webhooks. Permanent failures move to a dead-letter state and alert an authorised administrator.

No WhatsApp credentials, group IDs or deployment host are hard-coded. Provider settings are environment-driven and secrets are stored in the deployment secret manager. Delivery must be disabled safely when configuration is absent.

### WhatsApp group compatibility constraint

Do not assume the official WhatsApp Business Platform can post to an arbitrary existing personal or community group. Meta documents a WhatsApp Groups API, but the integration must validate the account's eligibility, group creation/join flow, participant limits and supported message types before selecting it. If the intended Council group cannot be served by the official API, use a compliant alternative such as approved one-to-one delivery to opted-in council recipients or another channel. Do not use WhatsApp Web scraping, unofficial linked-device libraries or browser automation to send messages.

The application must support previewing the exact message and source brief before dispatch. Message length limits require deterministic chunking with a shared brief ID and sequence numbers; the full brief remains available in the Council platform.

## 7. Automation and reliability requirements

- Use a durable database outbox; do not rely on in-memory background tasks for critical delivery.
- Use a worker and scheduler for cycle closing, digest preparation, reminders, retries and webhook reconciliation.
- Make event processing idempotent.
- Keep an append-only audit trail for report submission, review, brief generation, approval, dispatch and delivery status.
- Preserve Africa/Nairobi as the initial organisation timezone, while keeping timestamps timezone-aware and configuration-driven.
- Support manual retry and safe cancellation before dispatch.
- Never mark a message delivered solely because the provider accepted the API request.
- Keep the system fully useful when WhatsApp is unavailable: reports and briefs remain accessible in the Council platform and can be exported.
- Avoid sending sensitive personal information or raw private evidence into WhatsApp. Send concise summaries and authenticated links to the Council platform.

## 8. Deployment independence

The hosting provider has not been selected. Keep database, Redis/queue, object storage, public API origin, frontend origin, WhatsApp provider and secrets configurable through environment variables. Do not introduce provider-specific assumptions into domain logic.

## 9. Implementation sequence

1. Governance domain and append-only organisational register.
2. Authenticated member appointments and permission model.
3. Structured task/report submission and private evidence storage.
4. Council Brief generation and Council feed.
5. Durable outbox, approval workflow and provider-neutral delivery interface.
6. WhatsApp provider integration after group/API eligibility and destination are confirmed.
7. Six-day cycle scheduler, reminders, appeals and automated accountability evaluation.
8. Audit, monitoring, retention, backups and security acceptance.

## 10. Acceptance criteria

- The API always exposes exactly six permanent seat definitions.
- Specialist seats cannot become active without central approval.
- Specialist-seat retirement never deletes historical records or breaks old report references.
- An unauthorised user cannot submit, read or review another member's reports.
- An accepted report reliably creates or updates a Council Brief/outbox item, including after worker restart.
- Reprocessing the same event does not create duplicate briefs or WhatsApp messages.
- The exact outbound message is previewable and tied to its source report IDs.
- Delivery status reflects provider acknowledgements and webhooks accurately.
- WhatsApp failure never loses a report or blocks Council review.
- No deployment host or provider is assumed before configuration is supplied.
