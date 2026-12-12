# MaxTotalSec

**Multi-layer security monitoring for physical access, network activity and AI tool usage.**

MaxTotalSec collects events from door readers, VPN and file servers, honeypots and AI-site uploads. It scores each event with a behavioral AI, correlates related events across layers into incidents, and proposes response actions that a human approves from a web console or a phone.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![MQTT](https://img.shields.io/badge/MQTT-Mosquitto-660066?logo=eclipsemosquitto&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![Expo](https://img.shields.io/badge/Expo-SDK%2051-000020?logo=expo&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

## Features

- **Three layers, one pipeline:** physical (BLE badge taps), digital (VPN logins, file transfers, honeypots) and AI (uploads to ChatGPT, Claude, Gemini and similar sites).
- **Behavioral scoring:** each event gets a 0–100 risk score from per-user baselines, an Isolation Forest and deterministic rules, plus reasons a person can read.
- **Cross-layer correlation:** events from the same person or IP within 15 minutes become one incident with a timeline.
- **Human-in-the-loop response:** proposed actions (`revoke_session`, `disable_badge`, `block_ip`, `lock_zone`) wait for approval and can be reversed.
- **Deception:** a fake SSH server, a fake admin page and honeytokens.
- **Phone as badge:** Ed25519 challenge-response between phone and door reader, with replay and clone detection.
- **Prompt-injection-safe LLM summaries:** the LLM can't change a score or trigger an action.

## Architecture

```mermaid
flowchart LR
    P["Phone app<br/>BLE badge taps"] --> M
    H["Honeypot<br/>SSH · HTTP"] --> M
    S["Simulators<br/>VPN, downloads, uploads"] --> M
    M(["MQTT<br/>Mosquitto"]) --> W["Worker<br/>normalize · score · correlate"]
    W <--> AI["Behavioral AI"]
    W --> DB[("PostgreSQL")]
    DB <--> API["FastAPI<br/>REST + WebSocket"]
    API --> C["Console"]
    API --> PA["Phone app<br/>approvals"]
    API -- "approved actions" --> M
```

Sources publish events to MQTT. The worker normalizes each event, scores it with the AI, stores it, and groups related events into incidents. A score of **70+** opens an incident, and **50–69** joins an existing one. For each incident the worker proposes responses, which a responder approves in the console or on the phone. Approved actions go back out over MQTT to the honeypot and the door system.

More detail: [Architecture](docs/ARCHITECTURE.md) · [Behavioral AI](docs/AI.md) · [Security](docs/SECURITY.md)

## Getting started

### Requirements

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine with Compose v2)

### Run

```bash
git clone https://github.com/DarkThemeGeek/MaxTotalSec.git
cd MaxTotalSec
cp .env.example .env            # Windows PowerShell: Copy-Item .env.example .env
docker compose up -d --build
```

| Service | URL |
|---|---|
| Control room | http://localhost:3000 |
| API docs | http://localhost:8000/docs |
| Phone app | `http://<laptop IP>:8090` |
| Honeypot | `nc localhost 2222` · http://localhost:8080/admin |

**Demo accounts:**

| Username | Password | Role |
|---|---|---|
| `analyst` | `analyst123` | Read-only |
| `responder` | `responder123` | Approve actions, run scenarios |
| `admin` | `admin123` | Everything, including reset |

To stop, run `docker compose down`. Add `-v` to also delete the database.

### Phone app

```bash
./start-mobile-docker.sh        # prints a QR code for http://<laptop IP>:8090
```

Scan the QR code with the phone, which must be on the same Wi-Fi as the laptop. The app runs in the browser, with a simulated Bluetooth reader running the same Ed25519 handshake. For native builds and real Bluetooth, see [mobile/README.md](mobile/README.md).

### Optional: LLM summaries

To have Claude write the incident summaries, set `ANTHROPIC_API_KEY` in `.env`. Without a key, an offline template is used. All settings are listed in [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## Demo scenarios

Run them from the console's top bar as `responder`, or from the CLI:

```bash
docker compose run --rm worker python -m simulator.impossible_travel
docker compose run --rm worker python -m simulator.insider
docker compose run --rm worker python -m simulator.honeypot_scan
```

| Scenario | What happens | Result |
|---|---|---|
| `impossible_travel` | Badge-in in Cluj, then a VPN login from São Paulo 5 minutes later | Incident, risk 85: physical + digital |
| `insider` | Late-night badge-in, an 800 MB download (28× normal), upload to chatgpt.com, honeytoken opened | Incident, risk 100: physical + digital |
| `honeypot_scan` | External IP probes the fake SSH, reads the decoy `.env`, uses the fake AWS key | Incident, risk 100 on the IP: `block_ip` proposed |

As `admin`, **Reset** in the console clears all events and incidents.

## Project structure

```
ai/           Behavioral AI: features, Isolation Forest, rules, explanations, summaries
backend/      FastAPI app (app/) and the MQTT ingestion worker (worker/)
console/      Control room dashboard (React + TypeScript + Vite)
mobile/       Phone app (React Native + Expo): BLE badge and approvals
honeypot/     Fake SSH and HTTP decoys
simulator/    Demo scenarios
db/           PostgreSQL schema and seed data
data/         Synthetic training data
docs/         Architecture, AI, security, configuration, API contract
tests/        Unit and integration tests
mosquitto/    MQTT broker configuration
start-all.sh / start-all.ps1   Start everything (Mac/Linux / Windows)
stop-all.sh / stop-all.ps1     Stop everything
start-mobile-docker.sh         Start only the phone app
start-tunnel.sh                Public link for testing on phones (demo only)
```

## Testing

```bash
# AI unit tests (no Docker needed)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m tests.test_rules
python -m tests.test_model

# Integration tests (with the stack running)
cd tests && python test_all.py
```

## Troubleshooting

- **The phone can't open the page:** guest and campus Wi-Fi often block traffic between devices. Use a phone hotspot, or run `./start-tunnel.sh` for a temporary public link. Stop it afterwards with `docker compose stop tunnel`.
- **Events have no score:** the model trains at startup, so check `docker compose logs worker`.
- **Honeypot hits show `192.168.65.1`:** this is expected on macOS, because Docker Desktop hides the source address.

## Documentation

| Document | Contents |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Services, event pipeline, MQTT topics, correlation, response actions, BLE protocol, honeypot, database |
| [docs/AI.md](docs/AI.md) | AI modules, anomaly detection, rules and scores, retraining, LLM summaries |
| [docs/SECURITY.md](docs/SECURITY.md) | Security controls and OWASP test results |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Environment variables |
| [docs/API_CONTRACT.md](docs/API_CONTRACT.md) | REST and WebSocket API contract |
| [docs/AI_INPUT.md](docs/AI_INPUT.md) | AI input format |
