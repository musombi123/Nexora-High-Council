# Responsibility automation

## Evaluation

The existing automation run evaluates both specialist work assignments and the central Responsibility Register.

Responsibility records are eligible for monitoring only while they are in an open operational state: `assigned`, `accepted`, `in_progress`, `blocked`, or `changes_requested`. Proposed, submitted, accepted-complete and cancelled records are not treated as active delivery work.

The evaluator creates in-app notifications for:
- **Due soon:** the assignee, when a due date falls within the Chair-configured reminder window.
- **Overdue:** the assignee and accountable owner; the Chair is included only when the central overdue-escalation policy is enabled.
- **Blocked:** the assignee and accountable owner; the Chair is included only when the central blocked-escalation policy is enabled.

Each recipient has their own notification preference. Idempotency keys include the responsibility ID, version, category and recipient, so repeat runs do not duplicate the same alert. A reassignment creates a new responsibility version and therefore a new notification identity.

Monitoring does not change responsibility status, grant authority, accept deliverables, independently verify evidence, assign fault, impose sanctions or reassign work. The recorded owner, assignee and reviewer remain responsible for their respective human decisions.

## Council Brief snapshot

Generated Council Briefs retain the accepted/verified report inputs and add a separate aggregate snapshot of the current active Responsibility Register. The snapshot includes open, overdue, blocked and submitted-awaiting-review counts.

Responsibility records do not currently carry a reporting-cycle reference. The snapshot is therefore explicitly labelled as a point-in-time view of the full register, not as a metric belonging to the selected reporting cycle. It contains no private evidence references.

## WhatsApp hand-off

The Chair can prepare an operational digest from recent overdue and blocked in-app alerts. The API returns a `wa.me` URL with the text prefilled and records the digest as `prepared_not_sent`. A human must choose the destination, review the text and tap Send in WhatsApp. The platform does not send the message and cannot claim delivery.

## Scheduling boundary

The protected `POST /api/v1/automation/run` endpoint accepts a configured `AUTOMATION_JOB_TOKEN`. The Chair can also run an evaluation manually through `POST /api/v1/automation/run-now`.

An endpoint is not a scheduler. No recurring background schedule is installed by this change. A supported scheduler or external trigger must be configured before periodic automation can be described as running automatically.
