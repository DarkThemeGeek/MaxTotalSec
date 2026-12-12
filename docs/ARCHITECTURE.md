# Architecture

How events move through MaxTotalSec, from the sources to an approved response. For the AI itself, see [AI.md](AI.md).

## Overview

```mermaid
flowchart LR
    subgraph Sources
        P["Phone app<br/>BLE badge taps"]
        H["Honeypot<br/>SSH :2222 · HTTP :8080"]
        S["Simulators<br/>VPN, downloads, uploads"]
    end

    P -- "secsys/physical/#" --> M
    H -- "secsys/honeypot/#" --> M
    S -- "secsys/digital/#<br/>secsys/honeytoken/#" --> M

    M(["Mosquitto<br/>MQTT broker"]) --> W["Worker<br/>normalize → enrich → score → correlate → propose"]
    W <--> AI["ai/<br/>rules + Isolation Forest"]
    W --> DB[("PostgreSQL")]
    W -- "secsys/internal/*" --> M

    DB <--> API["FastAPI<br/>REST + WebSocket"]
    M --> API
    API --> C["Console<br/>React :3000"]
    API --> PA["Phone app<br/>approvals"]
    API -- "secsys/actions/{id}/result" --> M
```

| Service | Container | Port(s) | Role |
|---|---|---|---|
| `postgres` | `mts-postgres` | 5432 | Events, incidents, actions, entities, zones, badges, honeytokens |
| `mosquitto` | `mts-mosquitto` | 1883 (MQTT), 9001 (WebSockets) | Event bus between all components |
| `worker` | `mts-worker` | – | Ingestion, AI scoring, correlation, action proposals. **Runs as exactly one instance**, because the AI's stateful rules need events in order |
| `api` | `mts-api` | 8000 | REST API, WebSocket live feed, JWT auth |
| `console` | `mts-console` | 3000 | Control room dashboard (nginx proxies `/api` to the API) |
| `mobile` | `mts-mobile` | 8090 | Phone app built for web (nginx proxies `/api` and `/mqtt`) |
| `honeypot` | `mts-honeypot` | 2222, 8080 | Fake SSH server and fake admin page |
| `tunnel` | `mts-tunnel` | – | Optional Cloudflare tunnel for the phone app (`tunnel` profile, off by default) |

## Event pipeline

The worker (`backend/worker/consumer.py`) subscribes to the input topics and processes each message in order:

1. **Normalize** (`services/normalizer.py`): validate the message and map it to the shared event schema.
2. **Enrich** (`services/ingestion.py`): add the zone's city and coordinates to badge events, so location-based rules work across layers.
3. **Score** (`services/scoring.py` → `ai.model.analyze_event`): returns `{final, anomaly, rule, rules_fired, reasons}`. If the AI fails, the event is still stored, without a score.
4. **Store** the event, its risk score and its reasons in PostgreSQL.
5. **Correlate** into an incident (see [Incident correlation](#incident-correlation)).
6. **Propose** response actions for new or escalated incidents, and notify subscribers.
7. **Publish** results to `secsys/internal/events`, `secsys/internal/incidents` and `secsys/internal/actions`. The API relays them to WebSocket clients.

The worker also listens on two control topics: `secsys/control/retrain` (retrain the model) and `secsys/control/reset` (clear the AI's short-term memories).

## Event schema and MQTT topics

Every source publishes JSON in one shared format:

```json
{
  "id": "4a15544d-c5e7-4e8a-ba57-8a8ea9488d99",
  "timestamp": "2026-12-05T10:34:51.123Z",
  "source_layer": "physical",
  "source_id": "reader_02",
  "entity": { "type": "user", "id": "u-andrei" },
  "event_type": "badge_in",
  "severity": 0,
  "details": {
    "method": "ble",
    "success": true,
    "reader_id": "reader_02",
    "zone_id": "server_room",
    "signature_valid": true
  }
}
```

| Topic | Published by | Content |
|---|---|---|
| `secsys/physical/{zone}/{reader}` | Phone app, simulators | Badge taps |
| `secsys/digital/{source}` | Simulators (VPN gateway, file server, web proxy) | Logins, downloads, uploads |
| `secsys/honeypot/{ssh\|http}` | Honeypot | Every attacker interaction |
| `secsys/honeytoken/{token}` | Decoy shares | Access to bait files or credentials |
| `secsys/internal/events` | Worker | Stored events with risk and reasons |
| `secsys/internal/incidents` | Worker | New or updated incidents |
| `secsys/internal/actions` | Worker | Proposed actions |
| `secsys/actions/{id}/result` | API | Executed or reversed actions, for enforcement points |
| `secsys/control/{retrain\|reset}` | API | Control commands for the worker |

The full contract is in [docs/API_CONTRACT.md](API_CONTRACT.md), and the AI input format is in [docs/AI_INPUT.md](AI_INPUT.md).

## Incident correlation

| Score | Band | Effect |
|---|---|---|
| ≥ 70 | Red | Opens a new incident, or joins an open one for the same entity |
| 50–69 | Amber | Joins an existing incident for the same entity, if there is one |
| < 50 | Normal | Stored only |

Events for the same entity (`entity_type` + `entity_id`) within **±15 minutes** (`INCIDENT_WINDOW_MIN`) are joined to the same incident. The incident's risk is the highest risk among its events, and it records which layers are involved, so a badge tap followed by a VPN login appears as one *physical + digital* incident.

## Response actions

| Action | Effect | Enforced by |
|---|---|---|
| `revoke_session` | Ends the user's active session | Session owner, via `secsys/actions/{id}/result` |
| `disable_badge` | Sets the user's badge status to `disabled` | Database + physical layer |
| `block_ip` | Blocks the source IP | Honeypot / firewall, via MQTT |
| `lock_zone` | Locks a zone's doors | Database + physical layer |

**Approval rules:**
- Actions the **system proposes** for an incident are always created as `pending_approval`.
- Actions a **responder creates by hand** run immediately, unless they target a senior user (`sysadmin`, `executive`). Those wait for approval too.
- Private IP addresses (including Docker's `172.x` range) are never proposed for `block_ip`.
- Every action is reversible (`POST /actions/{id}/reverse`), and the approver, timestamps and reason are stored.

What gets proposed depends on the incident type:

| Incident type | Proposed |
|---|---|
| Impossible travel | `revoke_session`, `disable_badge`, `block_ip` (external IP) |
| Insider / honeytoken / shadow AI | `revoke_session`, `disable_badge` |
| Honeypot / external attacker | `block_ip` |

## Physical layer: BLE badge authentication

The phone acts as the badge, and the door reader verifies it with a challenge-response protocol (`mobile/src/services/bleAuth.ts`, `crypto.ts`):

1. The phone scans for and connects to the reader's BLE service.
2. The reader sends a fresh nonce, signed with its Ed25519 key. The phone checks it against the **pinned reader public key** (`EXPO_PUBLIC_READER_PUBLIC_KEY`).
3. The phone signs the nonce and a counter with its own Ed25519 key, which is kept in Expo SecureStore (Keystore-backed on Android).
4. Both sides check the nonce's freshness, the replay counter and the signal strength. Repeated failures trigger a lockout.
5. The result is published as a `badge_in` event. If the reader or the phone can't prove its identity, the event carries `signature_valid: false`, and the AI scores it as a cloned badge (90).

The PIN is checked on the phone and is never sent over BLE or the network. Without a pinned reader key, real-BLE authentication fails closed. Generate a reader keypair with `node mobile/tools/reader-keygen.js`.

| Zone | Reader |
|---|---|
| `office_a` | `reader_01` |
| `server_room` | `reader_02` |
| `office_b` | `reader_03` |
| `lab` | `reader_04` |

## Honeypot and honeytokens

`honeypot/server.py` runs two decoys:

- **Fake SSH** on port 2222: accepts a login, answers a small set of shell commands with canned output, and serves a decoy `.env` with a fake AWS key.
- **Fake HTTP admin page** on port 8080: `/admin`, `/.env` and similar paths.

Nothing the attacker sends is executed. Every interaction is published to `secsys/honeypot/{ssh|http}` with the source IP. When `block_ip` is approved, the honeypot receives it on `secsys/actions/{id}/result` and refuses that IP.

**Honeytokens** are bait files and credentials stored in the `honeytokens` table. Any access scores 100. They can be rotated with `POST /api/v1/honeypot/honeytokens/{id}/rotate`.

> On macOS, Docker Desktop hides the real source address, so local attacks show up as `192.168.65.1`.

## Database

The schema is in `db/init.sql`. PostgreSQL loads it on first start, together with seed data (users, zones, badges, honeytokens).

| Table | Contents |
|---|---|
| `entities` | Users and devices: display name, role, home city and country, current risk score |
| `zones` | Physical zones: location, locked / occupied / alert state |
| `badges` | Badge per user: `active` / `disabled` |
| `events` | Every normalized event, with `risk_score`, `reasons` (JSONB) and `details` (JSONB) |
| `incidents` | Correlated incidents: entity, risk, layers, status |
| `incident_events` | Links between incidents and events (the timeline) |
| `actions` | Proposed and executed actions: status, approver, high-impact flag, reversibility |
| `honeytokens` | Bait files and credentials: `armed` / triggered |
| `push_tokens` | Expo push tokens for mobile notifications |

---

[← Back to README](../README.md)
