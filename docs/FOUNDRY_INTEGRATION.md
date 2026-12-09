# High Council ↔ Nexora Foundry integration

## System boundary

The High Council remains the system of record for constitutional authority, appointments, responsibility approval, assignee acceptance and independent review. Nexora Foundry remains the system of record for project execution, project files, local compute, builds and production artifacts.

The integration exchanges only approved work-package metadata and execution status/evidence references. It never transfers source media, game projects, local filesystem paths, device identifiers, hardware metrics, signing credentials or binaries to the Council.

## Lifecycle

1. A responsibility is proposed and approved under the existing Chair-controlled workflow.
2. The named assignee accepts the approved responsibility in the Council.
3. Acceptance creates a durable, idempotent Foundry outbox record. Proposed or merely approved-but-unaccepted work is not sent.
4. The automation cycle delivers pending records to Foundry using HMAC-SHA256 service authentication.
5. Foundry records the assignment in its PostgreSQL control-plane register. Duplicate delivery is safe; conflicting reuse of an assignment reference is rejected.
6. Foundry work events are appended to its event journal. Council automation polls the ordered event feed and reconciles events against the exact responsibility ID and version.
7. Foundry may report started, blocked, resumed, submitted or reopened. A submitted event requires evidence references before the Council responsibility enters submitted status.
8. The recorded independent reviewer or Chair makes the final acceptance decision in the Council. Foundry cannot accept a Council deliverable.

## Security

Configure the following on the High Council API:
- `FOUNDRY_API_BASE_URL`: base URL of the Foundry control-plane API.
- `FOUNDRY_INTEGRATION_SECRET`: random shared secret of at least 32 characters.

Configure the same secret on Foundry as `NEXORA_COUNCIL_INTEGRATION_SECRET`.

Each request signs the method, URL path (excluding query parameters), Unix timestamp and exact request body bytes. Timestamps outside a five-minute window and invalid signatures are rejected. Secrets must never be committed to Git or exposed to the browser.

The integration uses Council user IDs as opaque cross-system references only. They do not map to Foundry accounts and grant no Foundry permissions. Project ownership and local-agent pairing remain governed by Foundry's own account identity.

## Operations and limitations

- Run `POST /api/v1/integrations/foundry/sync` as the Chair to deliver pending assignments and reconcile events immediately.
- Existing automation runs also attempt delivery and event reconciliation.
- The existing automation scheduler must be configured and triggered for recurring operation; this integration does not install a scheduler.
- The Foundry gateway stores assignments in the configured `NEXORA_DATABASE_URL` database. Run the Foundry control-plane service with that database configured.
- This phase establishes the secure work register and status/evidence exchange. A member-facing Foundry assignment inbox, Council-to-Foundry account linking, project attachment UI and automatic creation of local project tasks remain separate product work.
- No automatic PR merge, build acceptance, release publication, payment action or WhatsApp sending is performed.
