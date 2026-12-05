# MaxTotalSec – API Contract

## Conventions
- Base path: `/api/v1`, served behind the console's nginx proxy at `/api/`.
- Auth: JWT bearer token. `POST /auth/login` returns it. Roles: analyst (read, acknowledge), responder (approve actions), admin (manage users and honeypot config).
- Timestamps: ISO 8601 UTC.
- IDs: UUID strings.
- Errors: `{ "error": "code", "message": "human readable" }` with standard HTTP status codes.
- Pagination: `?limit=50&cursor=...` on list endpoints.

Event schema (shared by all layers):
```
{ id, timestamp, source_layer: "digital"|"ai"|"physical", source_id, entity: {type: "user"|"device"|"zone", id}, event_type, severity: 0-100, details: {} }
```

## Functional modules and ownership
| Module | Owner | Responsibility |
| --- | --- | --- |
| Core API and auth | D (Integration) | FastAPI app, JWT, roles, OpenAPI, DB models |
| Event ingestion | D | MQTT subscriber, normalization, event store |
| Honeypot | A | Decoy services, honeytoken triggers, publishes to MQTT |
| Behavioral AI | B | Baselines, anomaly scoring, LLM summaries |
| Physical layer | C | Simulator, zone and device registry, physical events |
| Rules and correlation | B (with D) | Known-bad rules, cross-layer correlation, incidents |
| Response actions | D | Session revoke, IP block, badge disable, door lock, approval flow |
| Console UI | D (or A if D is busy) | React dashboard |
| Phone app | Shared, or a fifth person | Alerts, incident detail, approvals |

## Endpoints

### Auth
- `POST /auth/login`: body `{username, password}`, returns `{access_token, expires_in, role}`.
- `GET /auth/me`: current user and role.

### Events
- `GET /events`: filter by source_layer, entity_id, event_type, since, min_severity.
- `GET /events/{id}`: one event with full details.
- `GET /events/stream` (WebSocket): live feed of normalized events. Used by the console.
- `POST /events/ingest`: internal endpoint for testing without MQTT. Requires admin role.

### Entities
- `GET /entities?type=user|device|zone`: list with current risk score.
- `GET /entities/{type}/{id}`: details, baseline summary, recent events, current score.
- `GET /entities/{type}/{id}/baseline`: learned baseline (typical hours, locations, download volume).
- `GET /zones`: physical zones and their current status (locked, occupied, alert state).
- `POST /zones/{id}/lock` and `POST /zones/{id}/unlock`: responder role, logged.

### Risk and AI
- `GET /risk/scores`: current scores per entity, sorted by severity.
- `POST /risk/retrain`: admin only, retrains the Isolation Forest on the current event store.
- `POST /ai/summarize/{incident_id}`: returns an advisory LLM summary and suggested next steps. Logs the input and output.

### Honeypot
- `GET /honeypot/hits`: captured interactions with source IP, service, and commands attempted.
- `GET /honeypot/honeytokens`: list of planted tokens and their status.
- `POST /honeypot/honeytokens/{id}/rotate`: admin only.

### Incidents
- `GET /incidents`: filter by status (open, acknowledged, resolved), severity.
- `GET /incidents/{id}`: includes timeline of linked events, correlated layers, risk score, and proposed actions.
- `POST /incidents/{id}/acknowledge`: analyst.
- `POST /incidents/{id}/resolve`: analyst, with a required note.

### Actions and approvals
- `GET /actions`: history of executed and pending actions, with who triggered them and whether they are reversible.
- `POST /actions`: body `{type: "revoke_session"|"block_ip"|"disable_badge"|"lock_zone", target, incident_id?, reason}`. Low-impact actions execute immediately. High-impact ones (for example, disabling a senior user) return `status: "pending_approval"`.
- `GET /actions/pending`: responder role, the approval queue for the phone app.
- `POST /actions/{id}/approve` and `POST /actions/{id}/reject`: responder role.
- `POST /actions/{id}/reverse`: reverses reversible actions (unblock IP, re-enable badge).

### Push
- `POST /devices/push-token`: registers an Expo push token for the phone app.
- Backend sends push when a high-severity incident opens or an action is pending approval (internal, not an endpoint).

## MQTT topics (contract between A, C, and D)
- `secsys/honeypot/{service}`: honeypot events (A publishes).
- `secsys/honeytoken/{id}`: honeytoken access (A publishes, high severity).
- `secsys/physical/{zone}/{device}`: badge, door, and camera events (C publishes).
- `secsys/digital/{source}`: login, download, and upload events from the simulator (C publishes).
- `secsys/actions/{id}/result`: action execution results (D publishes; honeypot and simulator subscribe to react).

## Interface boundaries
- A → D: A only publishes to MQTT. D owns the store. A never calls the API directly.
- C → D: C publishes to MQTT and reads `secsys/actions/#` to apply door and badge actions in the simulator.
- B → D: B exposes `score_event(event) -> float` and `train(entities, events)`. D calls them inside the ingestion pipeline. B also provides `summarize(incident) -> str` for the AI endpoint.
- Console and phone → D: only through the REST and WebSocket endpoints above. Both use the same generated TypeScript client.

## Build order
- Hour 0–1: D publishes the OpenAPI skeleton with stub responses. Everyone agrees on the event schema and MQTT topics.
- Hour 1–4: each module works against its own stubs. A and C publish to MQTT, B works on fixture data.
- Hour 4 onward: D wires ingestion to real events. B plugs in scoring. Console and phone consume live endpoints.
