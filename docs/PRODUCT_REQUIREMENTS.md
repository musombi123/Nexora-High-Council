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

The initial Chair authority is established through a one-time environment secret after the intended account authenticates. The Chair can appoint eligible applicants to one of the six permanent seats and vacate an appointment with a reason. Every appointment/vacancy is retained in the organisational register. The full Chair workspace, report review controls, Commoners progression and cycle management are not yet implemented.



### Chairperson bootstrap and permanent-seat appointment authority

The first Chairperson is established once through a strong environment-only `CHAIR_BOOTSTRAP_TOKEN` after the intended user has authenticated. Public signup cannot set authority. The bootstrap is one-time and the token should be removed from the environment after successful setup. The Chairperson is structurally separate from all six permanent seats. Only the Chairperson can appoint or vacate a permanent-seat holder; the server enforces seat uniqueness, user uniqueness, device eligibility and records each change in the organisational register. Historical appointment records are retained.

## 10. Confidentiality and data minimisation

The platform is for NEXORA Interactive Studios business only. Do not solicit personal matters in task reports. Collect only account and operational information necessary to run the organisation. Evidence is private by default, access-controlled and subject to retention policy. Do not expose private evidence through guessable public URLs.

## 11. Integrations

WhatsApp is a user-controlled click-to-send hand-off, not the system of record. The platform prepares the text and opens a `wa.me` link; an authorised human reviews the message and taps Send. The platform must not claim it sent or delivered the message. No Meta Business API integration or unofficial WhatsApp automation is used.

## 12. Non-functional requirements

- Server-side role and object-level authorisation.
- Secure password hashing, session management and optional mandatory 2FA for privileged roles.
- Rate limits and upload validation.
- Audit trail for appointments, reviews, cycle evaluations and status changes.
- Timezone-aware deadlines and idempotent scheduled jobs.
- Automated tests for seat-count invariant, device eligibility, evidence requirement and access control.
- Backups, monitoring and documented recovery procedures.


## 13. Five-level organisational structure and register

The approved structural model is one Chairperson at Level 1; exactly six protected permanent seats at Level 2; centrally approved specialist seats at Level 3; branch/unit leadership at Level 4; and combined members/contributors/observers at Level 5. Participation category is distinct from organisational level. The exact specialist catalogue and individual office duties are not finalised.

Specialist-seat creation, amendment, merger and retirement must use a central approval workflow and append-only organisational register. Retired records remain available for historical reporting and cannot receive new assignments.

## 14. Automated Council Brief and WhatsApp outbox

Accepted structured reports must trigger durable event processing. The system aggregates them into a versioned Council Brief with source report references, completed work, blockers, risks, evidence references and decisions requested. The brief is stored in the Council platform and placed in a durable outbox.

WhatsApp is a delivery channel only. The current workflow prepares a preview and requires a person to open WhatsApp and manually tap Send. The outbox remains `prepared_not_sent`; opening the link is not proof of dispatch or delivery. The platform must remain functional when WhatsApp is unavailable.

Do not use unofficial WhatsApp Web automation or claim delivery from the manual hand-off.

See [Governance Structure, Reporting Automation and WhatsApp Delivery](REPORTING_AND_WHATSAPP_AUTOMATION.md) for the architecture and implementation sequence.


## 15. Specialist-seat lifecycle controls

Authenticated participants may propose a specialist seat beneath one of the six protected permanent seats. A proposal records a unique stable code, proposed name, parent seat, rationale, proposer and timestamp. It remains proposed and cannot be treated as an active organisational position until the Chair approves it with a recorded decision note.

The Chair may approve or reject creation proposals. Rename, merge and retirement are separate change proposals and do not alter the active register until approved. Merges must target another active specialist seat under the same permanent parent. The source record is retained with status `merged` and a successor reference. Retired records remain in the register and cannot be reactivated by reusing their code.

All proposals and decisions create append-only organisational register events. The six permanent Level 2 seats are application-controlled constants; specialist-seat administration cannot create, delete, rename or merge them. Existing historical report references are not rewritten when a specialist seat is merged or retired.

## Specialist-seat appointments

- Only the Chair may create or vacate a Level 3 specialist-seat appointment.
- Appointment targets must be approved members (`member` with `high_council` standing); applicants and the Chairperson are ineligible. Observer and external-participant appointment rules remain undefined and are not enabled by this phase.
- Only an active, approved specialist seat may be occupied. A pending structural change on the seat blocks new appointments.
- At most one active appointee may occupy a specialist seat, and a member may hold at most one active specialist-seat appointment. A member may retain their existing permanent Council appointment independently.
- Appointment and vacancy records are historical and append-only in effect; ending a specialist appointment does not alter membership or permanent-seat standing.
- Specialist appointment grants no Council-wide voting, Chair, permanent-seat appointment, structural approval or policy authority. Detailed duties and operational permissions remain pending formal organisational approval.


## 16. Specialist-seat mandate governance

Each active Level 3 specialist seat may have a versioned mandate defining its purpose, responsibilities, expected outputs, reporting requirements, authority boundaries, working interfaces and success measures. Any authenticated participant may submit a proposed mandate for central review. Only the Chair may approve or reject a proposal under the current central authority implementation.

Only one mandate proposal may be pending per specialist seat, and only one approved mandate version may be active at a time. Approval supersedes the previous active version without deleting historical versions. Every proposal and decision creates an organisational register event.

An approved mandate documents the role's remit. It does not automatically create software permissions, budget authority, Council voting rights, appointment powers, Chair authority or any capability outside its explicit approved scope. Application permission grants must be separately designed, reviewed and tested. Tenure, succession, performance sanctions and detailed delegation rules remain undecided.


Mandate revision note: each approval must retain the preceding version and its decision record; a proposal remains non-operative until the central decision is committed successfully.


## 17. Specialist work allocation and delivery acceptance

The Chair may issue a bounded work assignment only when all of the following are true:
- The target Level 3 specialist seat is active.
- The selected mandate is the currently approved active version for that same seat.
- The assignee is the active appointee of that specialist seat.
- The assignee remains an approved member.

Each assignment records its objective, required deliverable, acceptance criteria, optional timezone-aware due date, mandate version, appointment reference, issuer and assigned member. Assignment does not create authority over other members, teams, budgets, systems or decisions.

The assigned appointee may record progress, blockers and evidence references, then submit the deliverable for central review. Submission is not acceptance. Only the Chair may accept a submitted deliverable, request changes or cancel an open assignment. Acceptance requires a submission note and at least one evidence reference. Closed assignments cannot be silently reopened.

Assignment events are append-only and record issuance, progress updates, submission and central decisions. Members can read only their own assignments and history; the Chair can read the central register. A specialist appointment ending removes the member's ability to update that assignment. Existing assignment history remains retained.

No free-text mandate field is interpreted as a software permission. The current assignment issuer is the Chair only; broader delegation is not enabled until a separate permission model is approved.


## 18. Controlled reporting cycles and accountability monitoring

The Chair may open a reporting cycle with a unique reference, period label and timezone-aware start/end timestamps. Reports and specialist assignments may be associated with an open cycle. Submissions and assignments that specify a cycle reference must reference a registered, open cycle; closed cycles reject new linked reports and assignments.

The Chair dashboard calculates live operational counts from recorded records:
- Specialist assignments issued, overdue, blocked, submitted for acceptance and accepted.
- Submitted assignments with no evidence references.
- Reports submitted, pending review, correction requested, accepted, verified and rejected.

Overdue status is derived from a due date and a non-terminal assignment state. It is not a background notification or an automatic finding of non-performance. Counts are not performance scores and do not infer misconduct, quality or effort.

The Chair closes a cycle with a reasoned note. The system preserves a closure snapshot containing the counts, timestamp, closing Chair and interpretation boundary. Closure is one-way; it does not erase records, accept deliverables, verify reports or close individual assignments. Cycle creation and closure are append-only events. Historical snapshots remain available for audit.

Monitoring is calculated when the dashboard is requested. Scheduled reminders, background jobs and WhatsApp distribution remain separate future work and must not be claimed as active automation until implemented and tested.
