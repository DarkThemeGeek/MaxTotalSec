# MaxTotalSec – backend branch (owner: D – Andreea)

Context for Claude Code. The team-wide contract is `docs/API_CONTRACT.md` (from the `ai` branch, written by B).
**The contract wins.** If something here disagrees with it, follow the contract and tell the team.

## Project in one paragraph
PoliHack v20, cybersecurity track. One control room collects security events from three layers
(physical, digital, AI), scores them with a behavioral AI, correlates them, and lets a human approve
responses (lock zone, block IP, disable badge, revoke session).
Brief: detect, block or deceive real threats (honeypots, behavioral analysis, AI-system protection, BLE/NFC).
Jury focus: compliance (NIS2, DORA), business value. Present layers in order physical -> digital -> AI.

## Team and branches
- `main` – integration only, merge via pull request
- `ai` – B: behavioral AI (`ai/` package), pitch
- `backend` – **this branch**, D: FastAPI, MQTT ingestion, PostgreSQL, actions, docker-compose
- `fontend` – D: React + Vite console (branch name has a typo, keep it)
- `phone-app` – C: Expo app, physical layer (BLE simulation), approvals
- A: honeypot (decoy services, honeytokens), publishes to MQTT only

## About me
2nd-year CS student, comfortable with Python, Java, C++, SQL (SQL Server labs). I code with a layered architecture.
New to FastAPI, MQTT, Docker. Work in small steps, tell me how to run and test each one.
This is a 48h hackathon: working demo > perfect code.

## Stack (this branch)
| Part | Tech |
|---|---|
| API | Python 3.12 (Docker image), FastAPI, Uvicorn, Pydantic v2 |
| Ingestion worker | Python 3.12, paho-mqtt 2.x, same image as API |
| DB | PostgreSQL 16, psycopg 3, plain SQL (no ORM), schema in `db/init.sql` |
| Event bus | Mosquitto 2: 1883 (MQTT), 9001 (WebSockets, used by the phone app) |
| Auth | JWT (PyJWT), hardcoded demo users per role, passlib/bcrypt optional |
| AI | imports the `ai` package from the `ai` branch: `train`, `score_event`, `explain`, `summarize` |
| Packaging | Docker Compose; local Python is 3.13 for scripts only |

## Layout
```
docker-compose.yml  .env.example  .gitignore
mosquitto/mosquitto.conf
db/init.sql
backend/
  Dockerfile  requirements.txt
  app/
    main.py  config.py  db.py  security.py
    models/        # pydantic: Event, Entity, Incident, Action, User
    repositories/  # SQL only, one file per table
    services/      # ingestion, scoring (wraps ai/), incidents, actions, push
    api/v1/        # routers: auth, events, entities, risk, honeypot, incidents, actions, devices
  worker/
    consumer.py    # MQTT -> normalize -> store -> score -> incident -> WebSocket broadcast
    normalize.py
simulator/         # digital-layer test traffic + scenario scripts (until C/A publish real events)
```
Rules: routers never run SQL, repositories never hold logic. Config only from env vars. Never commit `.env`.

## Event schema (from the contract, do not change)
```
{ id: uuid, timestamp: ISO 8601 UTC, source_layer: "digital"|"ai"|"physical",
  source_id: string, entity: {type: "user"|"device"|"zone", id}, event_type: string,
  severity: 0-100, details: {} }
```
Location, IP, country, zone, size_mb etc. live in `details`.

### Normalizer must tolerate (known differences)
- Phone app sends no `id` / `source_id` -> generate uuid, derive source_id from the topic.
- Phone app sends `severity` as `low|medium|high|critical` -> map to 25/50/75/95.
- Missing severity -> 0 (the AI score decides).
- Invalid JSON or schema -> log and drop, never crash the worker.

## MQTT topics (from the contract)
- `secsys/honeypot/{service}` (A), `secsys/honeytoken/{id}` (A, high severity)
- `secsys/physical/{zone}/{device}` (C), `secsys/digital/{source}` (C / simulator)
- `secsys/actions/{id}/result` (D publishes; A and C react)
Worker subscribes to `secsys/#` except `secsys/actions/#`.

## API (from the contract, base `/api/v1`)
Priority 1 (needed for the demo): auth/login, auth/me, events (list, get, `/events/stream` WebSocket, ingest),
entities (list with risk), risk/scores, incidents (list, get, acknowledge, resolve),
actions (list, create, pending, approve, reject, reverse), devices/push-token, zones (list, lock, unlock).
Priority 2: entity baseline, risk/retrain, ai/summarize, honeypot hits and honeytokens.
Start with stub responses so console and phone can work in parallel, then wire real data.
Errors: `{ "error": "code", "message": "..." }`. Pagination `?limit=&cursor=`.
Roles: analyst (read, acknowledge), responder (approve actions), admin (everything).

## Pipeline (worker)
1. receive MQTT message -> normalize -> insert into `events`
2. `risk = ai.score_event(event)` (0-100), `reasons = ai.explain(event)` -> store on the event
3. risk >= 70 -> open a new incident or attach to an open incident for the same entity within 15 min
4. honeytoken event -> risk 100, critical incident immediately
5. propose actions for the incident (low impact execute now, high impact -> `pending_approval` + push)
6. broadcast event and incident to WebSocket clients

## Demo clock
Scenario scripts send their own `timestamp` (e.g. 02:00 UTC) so we never wait for real night time.

## Demo scenarios (same as `ai/synthetic.py`)
1. Insider leak: late login -> bulk download -> upload to external/AI site -> honeytoken opened
2. Credential theft: badge-in at the Cluj server room, VPN login from Brazil minutes later (impossible travel)
3. Honeypot scan: unknown IP probes decoy SSH/admin page -> IP blocked

## Gotchas
- Windows: Docker Desktop must show "Engine running". PowerShell scripts need `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- Phone must reach the laptop: same Wi-Fi may block device-to-device traffic -> use a phone hotspot.
- Keep a screen recording of the full demo as fallback.


## Collaboration and Git rules
- The backend teammate (D) owns: `backend/`, `db/`, `simulator/`, `docker-compose.yml`, `.dockerignore`,
  `backend/CLAUDE.md`, `docs/API_CONTRACT.md`. Only change these.
- Never edit `ai/`, `tests/` (AI tests), `data/`, `docs/users.json`, `docs/AI_INPUT.md` or the root
  `CLAUDE.md`: they belong to the AI teammate (B). Only import the `ai` package.
  If something is needed from the AI, stop and write the exact request for B instead.
- `.gitignore` is shared: only append lines at the end, never remove or reorder.
- Use only the AI's public API documented in `docs/AI_INPUT.md`
  (`train`, `score_event`, `analyze_event`, `explain`, `summarize`).
- Merges are one way: `origin/ai` into `backend`. Never merge `backend` into `ai`.
  `backend` into `main` happens once at the end, through a Pull Request.
- Do not run git commit, push, merge or destructive git commands (`push --force`, `rebase`,
  `reset --hard`). The teammate does that.
- After each change, run the end-to-end test and report the results:
  `docker compose up -d --build`, then
  `docker compose run --rm worker python -m simulator.impossible_travel --date 2026-12-05`,
  then `docker compose logs worker --tail 6`.
  Expected: badge_in amber (~58), vpn_login 85, one "Impossible travel" incident.

## API status (Step 3)
- Service `api` in docker-compose, port 8000, docs at http://localhost:8000/docs
- Demo logins: analyst/analyst123, responder/responder123, admin/admin123 (`backend/app/security.py`)
- WebSocket: `ws://localhost:8000/api/v1/events/stream?token=<JWT>` sends `{"type": "event"|"incident"|"action", "data": {...}}`
- The worker proposes actions for every incident (revoke_session, disable_badge if physical, block_ip if external IP),
  always `pending_approval`; push notifications go to registered Expo tokens.
- `POST /api/v1/ai/summarize/{incident_id}` calls `ai.summarize.summarize()` and stores the text on the incident.
  `ANTHROPIC_API_KEY` in `.env` (never committed) = Claude writes it; empty = offline template.
- Scenarios: `python -m simulator.impossible_travel` (Andrei, Cluj -> Sao Paulo) and
  `python -m simulator.insider` (Elena: late login -> 800 MB download -> upload to chatgpt.com -> honeytoken).
  Run them with `docker compose run --rm worker python -m simulator.<name>`.
- Not done yet: `/entities/.../baseline`, `/risk/retrain`, honeypot endpoints.
