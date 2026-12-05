# MaxTotalSec

**PoliHack v20 – Cybersecurity track.** One control room for three layers of defense:
**physical** (BLE badges, zones), **digital** (VPN, file server, honeypots) and **AI** (behavioral scoring,
shadow-AI detection, LLM summaries with prompt-injection safeguards). It **detects** attacks no single layer
sees, **deceives** attackers with honeypots and honeytokens, and **blocks** them, always with a human approving.

## Start everything (one command)

Requirements: Docker Desktop (Engine running).

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up -d --build
```

| What | Where |
|---|---|
| API + interactive docs | http://localhost:8000/docs |
| Live feed (WebSocket) | `ws://localhost:8000/api/v1/events/stream?token=<JWT>` |
| MQTT event bus | `localhost:1883` (WebSockets `9001`) |
| Control room console | http://localhost:3000 |
| Honeypot (decoys) | fake SSH `localhost:2222`, fake admin page http://localhost:8080/admin |
| PostgreSQL | `localhost:5432`, db `maxtotalsec`, user `mts` |

Demo logins: `analyst / analyst123`, `responder / responder123`, `admin / admin123`.

## Run the demo scenarios

```bash
docker compose run --rm worker python -m simulator.impossible_travel   # physical + digital
docker compose run --rm worker python -m simulator.insider             # insider leak + shadow AI + honeytoken
docker compose run --rm worker python -m simulator.honeypot_scan       # outside attacker on our decoys
docker compose logs worker --tail 30
```

1. **Credential theft / impossible travel**: Andrei badges into the Cluj server room at 04:00 (amber),
   "Andrei" logs in via VPN from São Paulo 5 minutes later (red). One incident, two layers.
   Proposed: revoke session, disable badge, block IP.
2. **Insider + shadow AI**: Elena badges into the empty office at 23:27, logs in at 23:30, downloads 800 MB
   (28× her average), uploads it to chatgpt.com, then opens a honeytoken file. One incident (physical + digital)
   that escalates at every step. Proposed: revoke session, disable badge.
3. **Honeypot scan**: an unknown IP probes the decoy SSH/admin page, reads a decoy `.env` and tries the fake
   AWS key inside it. Incident on the IP, block at the firewall proposed.

### Live honeypot (instead of scenario 3)

```bash
nc localhost 2222            # login admin / admin, then: ls, cat .env, whoami, exit
curl http://localhost:8080/admin
curl http://localhost:8080/.env
```

- **What it is:** `honeypot/server.py` runs a fake SSH server and a fake admin page.
- **What's published:** every interaction goes to `secsys/honeypot/{ssh|http}`. A command scores 95, and the console opens an incident on the attacker IP with `block_ip` proposed.
- **Safety:** nothing the attacker types is executed; all answers are canned text, and the AWS key it serves is a decoy.
- **Attacker IP on a Mac:** Docker Desktop hides the real source address, so attacks show up as `192.168.65.1`.

## How it works

```
 phone app (BLE badges) ─┐
 honeypot / honeytokens ─┼─► MQTT secsys/... ─► worker ─► PostgreSQL ─► API (REST + WebSocket) ─► console / phone
 simulators (digital)   ─┘                       │                         │
                                                 └─ Behavioral AI (ai/)     └─ approvals ─► secsys/actions/{id}/result
```

- **worker** (`backend/worker`): normalizes every message to one event schema, enriches badge events with the
  zone's location, scores each event with the AI (`ai.model.analyze_event`), stores it, and correlates events of
  the same person/IP within 15 minutes into **incidents**. For each incident it **proposes** responses, which wait
  for a human (`pending_approval`) and trigger a push notification.
- **AI** (`ai/`, see [docs/AI_INPUT.md](docs/AI_INPUT.md)): per-user baselines + Isolation Forest + rules
  (impossible travel, honeytoken, cloned badge, new country/device, download volume, shadow AI). Every score comes
  with human-readable reasons. `summarize()` writes an advisory incident summary (Claude if `ANTHROPIC_API_KEY`
  is set, template offline), and the LLM can never hide a high score or trigger an action.
- **API** (`backend/app`, contract in [docs/API_CONTRACT.md](docs/API_CONTRACT.md)): JWT login with roles
  (analyst / responder / admin), events, incidents with timeline, risk scores, zones, honeypot hits,
  actions with approve / reject / reverse, AI summaries, Expo push tokens.

## AI module (`ai/`)

Behavioral AI that scores every event 0–100 and explains why.

- **Anomaly detection:** Isolation Forest trained on normal behaviour only (synthetic, GDPR-safe:
  20 users × 30 days). Learns per-user habits: usual hours, weekends, download size, devices, countries.
- **Rules for the known-dangerous:** honeytoken = 100, honeypot = 80–95, cloned badge (invalid signature) = 90,
  impossible travel (> 900 km/h) = 85, 5× usual download = 80, upload to an AI site after a big download
  (shadow AI) = 75, new country = 70, new device = 60.
- **Final score** = max(rule, anomaly). ≥ 70 opens an incident; 50–69 joins an existing one.
- **Explainable:** every score comes with human-readable reasons.
- **Summaries:** `summarize(incident)` writes an advisory summary. Event text is treated as untrusted
  (prompt-injection safe), the LLM never triggers actions, and every call is logged.
  Works offline with a template if no API key is set.
- **Demo switch:** `MTS_IGNORE_WEEKEND=1` (the hackathon runs on a weekend).
- **Results:** 98% of normal events score under 50; every attack scenario is caught.

Public API: `train`, `score_event`, `analyze_event`, `explain`, `summarize`. See [docs/AI_INPUT.md](docs/AI_INPUT.md).

## Compliance (NIS2 / DORA)

| Requirement | Where in MaxTotalSec |
|---|---|
| Incident detection and handling | Cross-layer correlation into incidents with a full timeline |
| Logging and traceability | Every event, score, reason, action, approver and LLM call is stored |
| Human oversight of automated decisions | System actions are only proposed, a responder approves, everything is reversible |
| Access control | Role-based API (analyst / responder / admin), badge disable, zone lock |
| Data protection (GDPR) | Synthetic data only; LLM input is minimized and logged |

## Repository

| Folder | Owner | What |
|---|---|---|
| `backend/`, `db/`, `simulator/`, `docker-compose.yml` | Backend | API, worker, database, scenarios |
| `ai/`, `tests/`, `data/`, `docs/AI_INPUT.md` | AI | Behavioral AI and its tests |
| `mobile/` | Phone app | Expo app: BLE badge, alerts, approvals |
| `honeypot/` | Honeypot | Fake SSH (2222) + fake admin page (8080), publishes to MQTT |
| `console/` | Console | React dashboard (http://localhost:3000) |

## Phone app (`mobile/`)

The physical layer: pick a demo user and a door, enter a PIN, and run an Ed25519 challenge-response
with a (simulated) badge reader. It runs as a **web app in the phone's browser**: there's **nothing to
install** on the phone (no Expo Go), Android or iPhone.

```bash
./start-mobile-docker.sh                 # starts everything, prints a QR code for http://<laptop IP>:8090
./start-mobile-docker.sh 192.168.1.23    # or give the laptop IP yourself
```

- **Open it:** scan the QR code with the phone camera, or type `http://<laptop IP>:8090` in the browser.
- **How it's served:** `docker compose up` builds the app (`expo export --platform web`) and serves it with nginx (`mobile/`, port 8090).
- **One address for everything:** nginx forwards `/api` to the API and `/mqtt` to the event bus, so the phone needs nothing else.
- **On the phone, Bluetooth is simulated:** browsers can't run the BLE handshake. It's the same Ed25519 protocol, using a virtual reader.

**If the phone can't open the page:** campus and guest Wi-Fi often block phone-to-laptop traffic.
1. **Phone hotspot (preferred):** connect the laptop to the phone's hotspot and run `./start-mobile-docker.sh` again. The new IP goes into the QR code.
2. **Public link (backup):** `./start-tunnel.sh` prints an `https://….trycloudflare.com` QR code that works on any network.
   - While it runs, **anyone with the link** can open the phone app and send events.
   - Stop it right after the demo: `docker compose stop tunnel`.

**Native app (developers only, needs Node.js 18+ and Expo Go):**
```bash
./start-all.sh                # Linux / macOS: npm install (first run) + Expo with a QR code
./start-all.sh --tunnel       # phone on a different network
.\start-all.ps1               # Windows PowerShell
./stop-all.sh                 # stop Expo
```

Expo Go runs the app in **simulation mode** (a virtual reader runs the same challenge-response),
so no Bluetooth hardware is needed. Real BLE needs a development build: see `mobile/README.md`.

- **Badge taps:** every tap is published to `secsys/physical/{zone}/{reader}` over MQTT WebSockets (port 9001). The backend stores it and the AI scores it.
- **Control room screen:** a responder can approve or reject actions from the phone.
- **Laptop address:** the phone must use the **laptop's Wi-Fi IP**, not `localhost`.
  - **Default:** the IP Expo serves the app from.
  - **Override:** set `EXPO_PUBLIC_MQTT_URL=ws://<laptop IP>:9001` and `EXPO_PUBLIC_API_URL=http://<laptop IP>:8000/api/v1` in `mobile/.env`, or edit the address on the login screen.
  - **Find the IP:** `ipconfig getifaddr en0` (macOS).

All data in this repository is synthetic.
