# Setup, deployment and recovery

Canonical Windows directory: D:/FlowFiles-Merged. Keep data, models, caches,
venv, generated builds and test artifacts here or in another explicit D: directory.
This standalone build uses a snapshot of the original database. Changes are not synchronized between copies.

Use Python 3.11 and Node 24. Run D-env.cmd in Command Prompt, create .venv, install
requirements.txt, npm ci, npm run typecheck, then npm run build. Run
python scripts/maintenance.py preflight. Missing model weights should disable
inference, not prevent basic CRM startup. Restore weights only from an authorized
local archive or a documented upstream model revision.

Before any migration, stop the server and run:

    python scripts/maintenance.py backup --destination D:/FlowFiles-Backups/new-backup
    python scripts/maintenance.py restore --source D:/FlowFiles-Backups/new-backup --destination D:/FlowFiles-Backups/restore-check

Use new directories. The utility refuses to overwrite existing backups/restores.
Check checksums and record counts. Backups contain private data: protect access
and define retention. Do not commit storage, originals, credentials or backups.
Do not use implicit positional legacy parcel remapping. Older schemas need an
explicit reviewed ID mapping and a dry run on a restored copy.

Demo mode is local-only and uses fictional records for a fresh database. Existing
databases are not populated with new fictional clients/meetings at import.
Use one server process/worker: the upload recovery coordinator is single-worker.
Never place loopback demo mode behind a public forwarding proxy.

Production requires FLOW_MODE=production, PyJWT[crypto], HTTPS FLOW_OIDC_JWKS,
FLOW_OIDC_ISSUER and FLOW_OIDC_AUDIENCE. A standard authenticating reverse proxy
must obtain an identity-provider session and forward the provider access token
to every /api request, including images. Require flowfiles:read and, for writes,
flowfiles:write scopes. This is a single shared workspace; multi-tenant isolation
has not been implemented. Deploy only after validating the actual identity
provider, access policy, HTTPS, backups, privacy and incident procedures.

Cloud calls require OPENAI_API_KEY and a positive FLOW_CLOUD_DAILY_CALLS. The
default is zero. Counts include failed attempts and are stored locally. This cap
does not represent a currency budget; set provider project spend limits as well.
Configured does not mean live-verified. Tests block external transports.

Local typed records and installed inference can work without internet. Satellite
tiles, Google Calendar and browser microphone recognition may not. Boundary-plan
view is the map fallback. Local ASR is not installed. Do not claim fully offline
voice. Original images retain EXIF: use an explicit retention/export policy.

Upload originals are staged on disk, queued in SQLite and recovered at startup.
Failed jobs keep staging originals and can be retried via /api/job/{id}/retry.
Calendar edits commit locally before a durable sync operation is processed.
Reconnect Google to retry pending operations. Test live sync on a disposable
calendar before using actual client meetings.
