# Full Responsibility and Accountability Framework

## Status and constitutional boundary

This document defines the next governance-system capability. It is an implementation specification, not an adoption of final office duties. It does not appoint anyone, create a new office, amend the six protected permanent seats, or grant authority.

The framework applies only to NEXORA Interactive Studios. It must not import RevelaCode people, permissions, records, or governance.

The approved five-level structure remains:
1. One Chairperson, separate from the six permanent seats.
2. Six protected permanent Council seats: Engine, Gameplay, Art / World, AI / NPC, Platform, Research.
3. Centrally approved specialist seats under one of the six permanent seats.
4. Branch and unit leadership, including temporary cross-functional project teams.
5. Members, professional contributors, volunteers, researchers, students/trainees, external contributors, and observers.

The six permanent seats remain protected. Specialist seats remain subject to central approval and the organisational register. Level 5 participation status never creates governance authority.

## 1. Accountability principles

Every formal responsibility record must have:
- One named accountable owner. Shared accountability is not permitted for a single responsibility.
- A responsible assignee or team that performs the work. The accountable owner may also be the assignee.
- A clearly defined outcome and deliverable.
- Objective acceptance criteria and an identified reviewer/acceptor.
- A scope statement and explicit authority boundary.
- A due date or an explicit statement that the responsibility is ongoing.
- Reporting cadence and escalation route.
- Evidence references and an evidence classification.
- A lifecycle state and complete append-only event history.

A person must never be held accountable for a deliverable, deadline, decision, or resource that was not formally assigned, accepted, or within their documented authority and reasonable control.

## 2. Responsibility versus authority

A responsibility assignment is an obligation to produce an agreed result. It is not, by itself:
- an appointment to a constitutional or organisational office;
- permission to manage or discipline another person;
- authority to spend, contract, hire, dismiss, publish, sign, or represent the studio;
- a Council vote, veto, appointment power, or Chairperson power;
- permission to access private records or systems.

Any such authority must be explicitly granted by a separate, approved policy and enforced through application permissions. Free-text mandate or assignment fields must never grant API permissions.

## 3. Responsibility classes

The system should distinguish these record classes:

### A. Constitutional and central governance responsibilities
Chairperson authority and the six permanent seats remain governed by the approved structure and future centrally adopted mandates. The platform must not invent individual seat duties. Until a mandate is approved, the system may record a proposed responsibility but must not present it as an active obligation.

### B. Specialist-seat responsibilities (Level 3)
Each responsibility must reference:
- an active specialist seat;
- its currently approved mandate version;
- the active appointment that authorises the appointee to act in that seat;
- a central issuing authority;
- an acceptance reviewer.

A superseded mandate does not rewrite existing history. New assignments must use the active version. Appointment expiry blocks further work updates but preserves records.

### C. Branch, unit, and project responsibilities (Level 4)
A branch, unit, or temporary project team must first exist as an approved register record with a named accountable lead and defined scope. Temporary project teams have an explicit start, review point, and closure condition. They do not become permanent seats by operating for a long period.

No Level 4 appointment or duty is implied merely because a person coordinates work.

### D. Contributor responsibilities (Level 5)
A contributor may accept a scoped task or deliverable under a named sponsor/owner. The record must identify the participation relationship (member, professional contributor, volunteer, researcher, student/trainee, external contributor, or observer) without treating that label as authority.

Observers receive no task-management, approval, or private-evidence access unless separately and explicitly authorised. External contributors receive only the access required for the agreed deliverable.

## 4. Required responsibility record

A future responsibility register should capture:
- stable reference and version;
- title, purpose, scope, expected outcome, deliverable;
- organisational level and responsibility class;
- parent seat, specialist seat, branch, unit, or project reference where applicable;
- accountable owner;
- responsible assignee(s);
- consulted parties and informed recipients where useful;
- issuer and issuing authority reference;
- reviewer/acceptor;
- approved mandate or policy reference;
- authority boundaries and exclusions;
- acceptance criteria;
- due date, start date, review cadence, and timezone;
- status, progress notes, blockers, dependencies, and risk;
- evidence references, evidence type, and verification state;
- decision notes and timestamps.

Use one accountable owner per record. If several teams contribute, record each as responsible/supporting participants while retaining one accountable owner.

## 5. Lifecycle and change control

Recommended lifecycle:
1. Draft — proposed, not yet an obligation.
2. Submitted — awaiting required approval.
3. Approved — scope, owner, authority, criteria and reviewer are valid.
4. Accepted — the assignee explicitly accepts the responsibility.
5. In progress — execution has started.
6. Blocked — a documented dependency or constraint prevents progress.
7. Submitted for review — deliverable and evidence submitted.
8. Accepted complete — reviewer records an evidence-based acceptance.
9. Changes requested — reviewer explains what is missing; work returns to execution.
10. Cancelled or withdrawn — reasoned decision; history retained.
11. Closed — final state, never silently deleted.

Changing the accountable owner, assignee, scope, acceptance criteria, due date, authority boundary, or reviewer must create a new version or a reasoned change event. Material changes require re-acceptance by the affected assignee. No retroactive edits to hide missed commitments or prior decisions.

## 6. Evidence and fair review

Evidence is not automatically true because it is attached or referenced. Store evidence metadata and distinguish:
- contributor-reported;
- submitted and awaiting review;
- reviewer-accepted;
- independently verified (only when a defined verification process has actually occurred);
- disputed or invalidated.

The system must retain who submitted, reviewed, accepted, disputed, or invalidated evidence and why. Do not expose private evidence to unrelated users. A completion claim is not an acceptance decision.

Review must assess the agreed deliverable and criteria, not personal loyalty, popularity, or unsupported impressions. A missed deadline should be contextualised with blockers, dependencies, scope changes, and resource constraints. The dashboard must not turn raw counts into a performance or misconduct score.

## 7. Escalation and accountability controls

Escalation should be procedural, proportionate, and traceable:
- approaching due date: notify the assignee;
- overdue: notify assignee and accountable owner;
- blocked: notify assignee and accountable owner;
- unresolved blocker: route to the named sponsor or central authority according to the approved escalation path;
- disputed acceptance: preserve both submissions and review decisions and route to an authorised reviewer.

Notifications are reminders, not findings of misconduct. No automatic penalty, suspension, demotion, removal, or adverse finding may be triggered by a missed deadline or low completion count.

A responsibility may not be escalated to someone who has no authority to resolve the blocker. Every escalation path must identify the authority and the permitted action.

## 8. Register, audit, and privacy

All responsibility creation, approval, acceptance, reassignment, amendment, review, evidence decision, escalation, cancellation, and closure events must be append-only and attributable to an authenticated actor.

The Chairperson may inspect the central register. Individuals may see their own responsibilities and only those team records explicitly shared with them. Reviewers may access records assigned to their review scope. No broad directory or evidence access should be inferred from organisational level alone.

Maintain retention and export controls. Do not send private evidence or sensitive personal data through WhatsApp. WhatsApp remains a manual click-to-send hand-off only; opening the composer is not proof of sending or delivery.

## 9. Automation requirements

Automation may:
- detect due dates, overdue states, blockers, stale updates, and missing evidence;
- send idempotent in-app reminders;
- prepare a review queue and Council digest from recorded data;
- identify incomplete responsibility records before approval;
- generate factual status summaries with links to source records.

Automation must not:
- invent responsibilities or office duties;
- assign a person to an office or responsibility without the required approval;
- fabricate evidence or verify evidence without an actual verification process;
- accept deliverables, discipline people, change appointments, or grant authority autonomously;
- infer that a WhatsApp message was sent or delivered.

## 10. Implementation sequence and acceptance gates

1. **Responsibility register and policy model:** versioned records, classes, explicit owner/assignee/reviewer, approval workflow, authority-boundary validation.
2. **Level 4 organisational units and project teams:** approved register records, accountable lead, lifecycle and closure.
3. **Level 5 participation and scoped task acceptance:** participation classification, sponsorship, narrow access, acceptance and withdrawal.
4. **Unified delivery workflow:** link specialist work, reports, cycles, notifications, and Council briefs without breaking existing history.
5. **Review, dispute and escalation:** evidence classifications, reasoned review, appeals/dispute route, escalation authority.
6. **Governance dashboard:** responsibility coverage, overdue/blocked/review queues, missing owners, missing criteria and audit trails; no arbitrary performance scores.
7. **Security and migration:** forward-only Alembic revisions, data-preserving migration, role/scope tests, access-control tests, audit tests and backup verification.

Acceptance requires that every active responsibility has exactly one accountable owner, a responsible assignee or explicit team, approved scope, acceptance criteria, a reviewer, and a traceable authority basis. Unapproved or expired appointments cannot create or update seat-scoped work. Historical records remain immutable. No responsibility record grants unapproved powers. All API access is tested for cross-user and cross-scope leakage.
