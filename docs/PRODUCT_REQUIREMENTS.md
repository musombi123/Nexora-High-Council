# Product Requirements — NEXORA Interactive Studios High Council

## 1. Organisation boundary

This application serves NEXORA Interactive Studios only. It has one organisation boundary and no tenant-creation or multi-organisation features. It is an independent website and repository, not a module inside Nexora Game Foundry.

## 2. Council seats

There are exactly six permanent seat definitions. Seat occupancy is separate from seat definition: a seat may be vacant, but a seventh seat can never be created.

| Seat | Name | Device requirement | Core responsibility |
|---|---|---|---|
| 1 | Engine | Laptop / desktop | Runtime stability, load time, crashes and exports |
| 2 | Gameplay | Laptop / desktop | Playability, controls, levels and scoring |
| 3 | Art / World | Laptop / desktop | Visual quality, maps, characters and UI |
| 4 | AI / NPC | Laptop / desktop | NPC behaviour, dialogue and generated worlds |
| 5 | Platform | Laptop / desktop | Website, login, uploads and Movie-to-Game flow |
| 6 | Research | Phone-capable | Fact-checking, competitor research and written findings |

Seat definitions are seeded by the application and cannot be created or deleted through normal administration.

## 3. Device eligibility

Signup asks whether the applicant has access to a laptop or desktop. A member without one may apply only for Research or Simple Duty roles. The server, not merely the UI, enforces eligibility. A member's declared device access can be reviewed and updated with an audit event.

The public-facing Simple Duty experience must work on mobile. Technical council workspaces are desktop-first and must explain the device requirement on smaller screens.

## 4. Member workspaces

Each appointed member sees only their own seat workspace and permitted reports. The Chair sees all six seats and organisation-wide operational records. Access is enforced on every API endpoint.

Each seat workspace includes:
- Seat number and name.
- Today's assigned tasks and structured checklist.
- Structured report details.
- Evidence upload or approved evidence link.
- Membership standing and cycle time remaining.

## 5. Report lifecycle

A report is assembled from structured task outcomes, a short factual detail field, and evidence. The member previews the generated report and presses **Send to High Council**. The server validates membership, seat assignment, task, evidence, file type/size and report completeness before accepting it.

Report format:

> Seat [Number] — [Seat Name] Report — [Date]  
> Tested: [Task]  
> Result: [Pass / Needs Fix / Failed]  
> Details: [Structured details]  
> Proof: [Evidence reference]  
> Verdict: [Pass / Needs Fix / Failed]

No report without proof can be submitted. The feed is report-only; no free-chat endpoint or general message composer is provided. Reports are immutable after submission; corrections are submitted as a linked follow-up or handled through a recorded review.

## 6. Simple Duty

Research and Commoners Simple Duty tasks must be achievable on a phone. Examples: review a supplied test video, research a competitor feature, verify a factual claim, or identify a bug visible in supplied media. The report is labelled **SIMPLE DUTY — PHONE** and follows the same evidence requirement. Screenshots are acceptable proof where relevant.

## 7. Six-day accountability cycle

A cycle is six calendar days from its recorded start, using the organisation's configured timezone. The system tracks submitted reports and verification outcomes. A cycle evaluation may flag:
- No submitted reports during the cycle.
- A report accepted without required evidence due to a system defect (this is a system incident, not automatically member misconduct).
- Three reports formally determined false by the Chair with recorded reasons and evidence.

The requested zero-report and three-false-report thresholds can trigger a proposed demotion at cycle close. Before an irreversible membership change, the member receives notice and a short appeal window. The system records the rule, evidence, decision, actor and timestamps. A technical outage or inaccessible assigned task pauses or adjusts the affected deadline.

## 8. Membership progression

High Council → Commoners → Observer.

- Commoners receive Simple Duty only.
- Observers can view permitted public/internal notices but cannot submit reports or participate in Council reporting.
- Returning to High Council requires completed Commoners tasks, system eligibility checks and Chair approval.
- Chair may manually vacate a seat; the action requires a reason and audit event.

## 9. Chair workspace

The Chair workspace shows all six seats, occupants, standing, cycle countdowns, vacancies, reports awaiting review, Commoners eligible for consideration and recent audit events. The Chair can approve, reject or request correction of reports, appoint eligible members, and manually vacate a seat with a recorded reason.

## 10. Confidentiality and data minimisation

The platform is for Nexora Systems business only. Do not solicit personal matters in task reports. Collect only account and operational information necessary to run the organisation. Evidence is private by default, access-controlled and subject to retention policy. Do not expose private evidence through guessable public URLs.

## 11. Integrations

WhatsApp delivery is an integration, not the system of record. The Council feed remains authoritative. Delivery requires a supported WhatsApp Business/API provider, verified destination and explicit configuration. Never automate posting into a personal WhatsApp group through unofficial scraping or browser automation.

## 12. Non-functional requirements

- Server-side role and object-level authorisation.
- Secure password hashing, session management and optional mandatory 2FA for privileged roles.
- Rate limits and upload validation.
- Audit trail for appointments, reviews, cycle evaluations and status changes.
- Timezone-aware deadlines and idempotent scheduled jobs.
- Automated tests for seat-count invariant, device eligibility, evidence requirement and access control.
- Backups, monitoring and documented recovery procedures.


## 12. Five-level organisational structure and register

The approved structural model is one Chairperson at Level 1; exactly six protected permanent seats at Level 2; centrally approved specialist seats at Level 3; branch/unit leadership at Level 4; and combined members/contributors/observers at Level 5. Participation category is distinct from organisational level. The exact specialist catalogue and individual office duties are not finalised.

Specialist-seat creation, amendment, merger and retirement must use a central approval workflow and append-only organisational register. Retired records remain available for historical reporting and cannot receive new assignments.

## 13. Automated Council Brief and WhatsApp outbox

Accepted structured reports must trigger durable event processing. The system aggregates them into a versioned Council Brief with source report references, completed work, blockers, risks, evidence references and decisions requested. The brief is stored in the Council platform and placed in a durable outbox.

WhatsApp is a delivery channel only. The initial workflow prepares a preview and requires authorised approval before dispatch. Delivery uses a provider adapter, environment-driven credentials, idempotency keys, bounded retries, dead-letter handling and provider webhooks. Provider acceptance is not equivalent to delivery. The platform must remain functional when WhatsApp is unavailable.

Do not use unofficial WhatsApp Web automation or assume an arbitrary existing group is supported by the official Groups API. Validate provider eligibility and group compatibility before activation. If group delivery is unavailable, use an approved compliant alternative.

See [Governance Structure, Reporting Automation and WhatsApp Delivery](REPORTING_AND_WHATSAPP_AUTOMATION.md) for the architecture and implementation sequence.
