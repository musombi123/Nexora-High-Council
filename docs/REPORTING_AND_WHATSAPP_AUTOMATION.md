# Governance Structure, Reporting Automation and WhatsApp Delivery

## Status

This document records the approved structural constraints and the proposed implementation architecture for the Nexora High Council platform. It does not finalise individual office duties, appointment rules, tenure, voting rules or the final specialist-seat catalogue.

### Current implementation increment (December 2026)

The API accepts authenticated reports and restricts contributors to their own submission history. Chair-only report review records accepted, rejected, correction-requested and verified decisions in append-only review history. Council-wide briefs include only accepted or verified reports and require a separate Chair approval before a WhatsApp click-to-send outbox item is created. Specialist-seat proposals and Chair-controlled creation, rename, merge and retirement workflows are now implemented with historical register records. Complete membership progression, assignment lifecycle and production database migrations remain future work.

WhatsApp delivery is deliberately **click-to-send**, not a Meta API integration. The application creates a WhatsApp deep link containing the exact brief. A user opens WhatsApp, reviews the prefilled text and taps Send. The application cannot confirm that WhatsApp opened, that the user sent the message, or that recipients received it. The outbox therefore remains `prepared_not_sent`; it must never be reported as sent or delivered.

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

The current API authenticates the submitter, records the active permanent-seat appointment at submission time (or `unassigned`), validates required report fields, and restricts report listing/brief preparation to the submitter. Evidence upload, evidence type/size validation, task assignment validation, review/verification and immutable correction workflows remain future work.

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

## 6. Council review and WhatsApp click-to-send

The Council Brief is prepared in the High Council platform. WhatsApp is a user-controlled hand-off channel, not the system of record. No Meta WhatsApp Business API integration, unofficial WhatsApp library, WhatsApp Web scraping or automated browser sending is part of this design.

The intended workflow is:
1. The platform prepares a deterministic brief from source report records and stores its source report IDs.
2. The user reviews the complete brief in the High Council interface.
3. The user selects **Open WhatsApp & Send**.
4. The platform opens the official WhatsApp deep link (`https://wa.me/?text=...`) with the brief prefilled.
5. The user reviews the text in WhatsApp and manually taps **Send**.
6. The user returns to the High Council platform; the platform does not claim delivery or mark the item sent merely because the link was opened.

The current implementation stores a `prepared_not_sent` outbox item. A deep-link launch is not proof that WhatsApp opened, the message was sent, or any recipient received it. The platform must keep these states distinct:
- `prepared_not_sent`: brief and hand-off URL created.
- `user_opened_whatsapp`: optional client-side intent telemetry only; not proof of sending.
- `user_confirmed_sent`: may be recorded only after an explicit user confirmation, clearly labelled as user-reported.
- `delivered`: not available through this manual flow and must never be inferred.

The complete brief and evidence references remain in the Council platform. WhatsApp message length limits may require a concise summary and a link to the full brief; never silently truncate source content. Do not include sensitive personal information or raw private evidence in the message.

The current API has a database-backed Chairperson authority and audited permanent-seat appointment controls. Central review and approval are API-enforced; a brief cannot create a WhatsApp outbox item until a Chair approves it.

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
4. Chair-only report review, append-only review history and cross-member Council Brief generation.
5. Separate Chair approval and durable manual WhatsApp click-to-send outbox.
6. WhatsApp provider integration after group/API eligibility and destination are confirmed.
7. Six-day cycle scheduler, reminders, appeals and automated accountability evaluation.
8. Audit, monitoring, retention, backups and security acceptance.

## 10. Acceptance criteria

- The API always exposes exactly six permanent seat definitions.
- Specialist seats cannot become active without central approval.
- Rename, merge and retirement require separate central approval and an audit event.
- Specialist-seat retirement or merger never deletes historical records or rewrites old report references.
- The six permanent seat definitions remain exactly six and cannot be altered by specialist-seat administration.
- An unauthorised user cannot submit, read or review another member's reports.
- Only accepted or verified reports can enter a Council-wide immutable brief.
- A brief cannot create a WhatsApp outbox item before a Chair approval decision.
- Reprocessing the same event does not create duplicate briefs or WhatsApp messages.
- The exact outbound message is previewable and tied to its source report IDs.
- Delivery status reflects provider acknowledgements and webhooks accurately.
- WhatsApp failure never loses a report or blocks Council review.
- No deployment host or provider is assumed before configuration is supplied.

## Specialist-seat appointment lifecycle

The Chair may appoint an existing approved member to an active Level 3 specialist seat and may record a reasoned vacancy. The system retains both active and vacated appointment records with appointing actor, timestamps, and reasons. A member can hold one active specialist appointment; a specialist seat can have one active occupant. The member's permanent-seat appointment, if any, is independent and is not changed by specialist appointment or vacancy.

This phase deliberately grants no unapproved operational powers. Specialist appointees do not receive Council-wide voting, Chair authority, appointment authority, specialist-register approval authority, or policy powers. The system exposes each member's own active specialist assignment and gives the Chair the appointment register. Office duties, term lengths, succession and observer/external-participant eligibility remain undecided.


## Specialist-seat mandates and remit control

The platform now supports versioned proposals for each active specialist seat. A mandate records purpose, responsibilities, outputs, reporting requirements, authority boundaries, working interfaces and success measures. The Chair reviews proposals and records a reasoned central decision. Approved versions supersede prior approved versions while retaining the historical record.

Mandate approval is not a permission grant. The application must not infer roles, API access, financial authority, Council votes or appointment powers from free-text mandate fields. Any future operational permission model must use explicit, separately approved capabilities with narrow scope and tests. No office duties are pre-populated as constitutional fact; they must be proposed and centrally approved.


## 11. Specialist work allocation and evidence-based acceptance

The operational delivery layer is separate from the constitutional register and mandate approval. The Chair issues a work assignment only against an active specialist seat, its current approved mandate version and the active specialist-seat appointment of an approved member.

An assignment captures:
- Objective and required deliverable.
- Explicit acceptance criteria.
- Optional timezone-aware due date.
- The exact approved mandate and appointment records used at issuance.
- The issuing Chair and assigned appointee.

The assigned member can record progress, blockers and evidence references. A submission must include a meaningful submission note and at least one evidence reference. It moves to 'submitted', not 'accepted'. The Chair then records one of three decisions: accept, request changes, or cancel. Acceptance is a separate event and requires a submitted deliverable with evidence. A requested revision returns the assignment to 'in_progress'; cancellation and acceptance are terminal states.

Every assignment lifecycle change is recorded in an append-only assignment event history and the organisational register for central decisions. Members can access only their own assignment records and history. Chair-only register and decision routes are authorised by the API. A member whose specialist appointment is no longer active cannot continue updating the assignment. Historical records are retained.

This phase intentionally keeps assignment authority Chair-only. It does not derive permissions from mandate text, confer management authority over other people, or create budget, Council voting, appointment or policy powers. Reassignment and delegated issuing authority are not enabled. If the mandate is superseded after assignment, the assignment retains its original mandate-version reference for audit; new assignments must use the currently active mandate.

This is an operational tracking layer, not a background auto-task generator. The system structures, records, monitors and prepares evidence-based reports for human decisions; it does not invent duties, fabricate evidence, or automatically declare work complete.


## 12. Reporting cycles and live accountability monitoring

The Chair opens each reporting cycle with a unique reference, period label, and timezone-aware start/end dates. Members may attach reports to an open cycle; the Chair may associate specialist assignments with that same cycle. The API rejects new linked submissions or assignments when the cycle is unknown or closed.

The authenticated cycle register exposes cycle metadata. The Chair-only dashboard calculates counts from recorded data: assignment totals, overdue assignments, blocked assignments, submitted assignments awaiting acceptance, accepted assignments, submitted work missing evidence references, and report totals by review status. Overdue is derived from the due date and current assignment state; it is not a judgement about a member.

Cycle closure records a reasoned Chair note and preserves a snapshot of the calculated counts, close timestamp and closing authority. An append-only event history records opening and closure. A cycle cannot be closed twice. Closing a cycle does not accept work, verify reports, erase source records or silently terminate assignments.

The monitor is request-driven live calculation, not a scheduled worker. It does not currently send automatic reminders or autonomously prepare WhatsApp messages. The existing WhatsApp flow remains Chair-approved, click-to-open and manually sent by a human.


## 13. Scheduled notifications and escalation foundation

The automation job endpoint is `POST /api/v1/automation/run`. It is designed to be invoked by an external scheduler or deployment cron; the application does not start an in-process scheduler. This keeps execution independent of the eventual hosting provider and avoids duplicate schedulers when multiple API workers run.

Configure a long random `AUTOMATION_JOB_TOKEN` secret and send it as `X-Automation-Job-Token`. If the secret is unset, the job endpoint returns 503; invalid credentials return 403. Configure `REMINDER_WINDOW_HOURS` (default 24) to control the upcoming-deadline window.

The job evaluates recorded specialist assignments and creates idempotent in-app notifications:
- deadline approaching: assigned contributor;
- overdue: assigned contributor and Chair;
- blocked: assigned contributor and Chair.

Terminal or submitted assignments are excluded from deadline escalation. Notifications use a unique idempotency key, so repeated scheduler invocations do not create duplicate alerts for the same assignment/event category. Members can read their own inbox and mark their own notifications as read. No member can read another member's notifications.

The Chair can prepare a seven-day overdue/blocked alert digest for WhatsApp. The digest is stored as `prepared_not_sent`; the platform opens a prefilled `wa.me` composer only. A human must choose the destination, review the text and tap Send. No automatic WhatsApp dispatch, delivery receipt, email delivery or SMS delivery is implemented.

The initial reminder implementation has since been expanded with member-level in-app preferences, a Chair-controlled global policy, reasoned policy-change history, manual Chair evaluation and durable execution records. The current supported escalation remains limited to the assigned contributor and optional Chair notification; additional escalation tiers, retry queues for external providers and scheduled Council Brief generation remain future work. See section 14 for the current operational controls and migration procedure.


## 14. Automation control plane, preferences and schema lifecycle

### Database schema management

The API no longer creates or mutates database tables implicitly at startup. Schema changes are applied from `services/api` using Alembic:

```bash
python -m pip install -e ".[dev]"
alembic upgrade head
```

The initial baseline migration is metadata-driven: on a fresh database it creates the complete current schema; on an existing create_all-era database it creates missing tables and indexes. It also adds the nullable `cycle_reference` field and its index to an older `specialist_work_assignments` table when absent. It does not rebuild tables or delete records. The baseline downgrade is intentionally blocked to prevent accidental destruction of the organisational register. Future schema changes require reviewed, explicit forward revisions.

Before applying this baseline to a valuable database, take and verify a backup. The migration does not claim to reconcile arbitrary hand-edited schemas; inspect schema drift and create a targeted migration if a deployment differs from the repository's known schema.

### Notification preferences

Every authenticated account can enable or disable supported in-app categories independently:
- `due_soon`
- `overdue`
- `blocked`

No preference row means enabled by default. Preference records are scoped to the signed-in user; one user cannot change another user's settings. At this stage only the in-app channel exists. Email, SMS and WhatsApp delivery preferences are not exposed because those channels are not implemented.

### Central automation policy

The Chair controls the global evaluator policy:
- master enable/disable switch;
- upcoming deadline window from 1 to 720 hours;
- whether the Chair receives overdue alerts;
- whether the Chair receives blocked-work alerts.

Contributor alerts remain governed by the contributor's own category preferences. A disabled global policy makes an automation run a recorded no-op; it does not delete prior notifications or alter assignments. The Chair can invoke a manual evaluation from the command centre. External scheduler runs and Chair-initiated runs are recorded with distinct trigger labels.

### Execution audit and operations

Each accepted run creates an execution record with a unique reference, trigger, status, start/completion timestamps, generated notification counts and a safe error summary. The Chair-only execution history exposes the latest 50 records. Failed runs are marked failed and do not expose exception traces or secrets through the API.

The scheduler endpoint remains `POST /api/v1/automation/run`, authenticated with `X-Automation-Job-Token`. The token is not exposed to browser code. The Chair's manual run uses the authenticated `POST /api/v1/automation/run-now` route. CORS explicitly permits the scheduler header for authorised browser-based operational tooling, but the job token should remain server-side.

The application still does not schedule itself. A hosting provider's cron service or an external scheduler must call the endpoint over HTTPS. Multiple scheduler invocations are safe against duplicate notification creation through recipient-scoped database uniqueness; every invocation is separately recorded. A distributed scheduler lease and automatic retry queue are not yet implemented.

### Current notification and delivery boundaries

- In-app alerts are persisted in the Council database.
- A notification being created does not mean it was read.
- A WhatsApp digest is still `prepared_not_sent`; opening a deep link is not proof of sending.
- The manual WhatsApp workflow does not expose delivery receipts.
- No email, SMS or Meta WhatsApp Business API integration is implemented.
- The system does not automatically invent assignments, determine misconduct, accept deliverables or grant authority.

### Operational release checklist

1. Back up the target database and verify the backup can be restored.
2. Configure the production `DATABASE_URL` and run `alembic upgrade head`.
3. Confirm `alembic_version` reports `0001_governance_schema`.
4. Configure a high-entropy `AUTOMATION_JOB_TOKEN` in the server secret store.
5. Configure HTTPS and restrict scheduler access at the hosting/network layer where available.
6. Configure the external scheduler cadence only after the hosting provider is selected.
7. Confirm the Chair's global policy and contributors' preferences.
8. Run a controlled manual evaluation and inspect the execution history and notification inboxes.
9. Test WhatsApp digest preview and manual hand-off without assuming a send or delivery receipt.
10. Confirm backups, monitoring and rollback procedures before opening access to the wider organisation.
