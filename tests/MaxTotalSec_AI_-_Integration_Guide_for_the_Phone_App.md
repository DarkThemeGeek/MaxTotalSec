# MaxTotalSec AI - Integration Guide for the Phone App

Dec 5, 2026 · @Mia

The phone app never calls the AI directly: it sends badge taps over MQTT, the backend scores every event with the AI, and the app reads scores, reasons and summaries back through the API and push notifications.

## How it fits

&#91;embedded content: badge tap to approval · 8 steps, AI steps highlighted\]

The phone app sits at both ends: it starts the chain with a badge tap and ends it when a responder approves an action. The AI (highlighted) runs inside the backend worker between those two moments.

## What the phone app must send

Each badge tap is published to MQTT. The backend normalizes it, so your current format (text severity, camelCase fields) is accepted, but three things must be right or the AI can't recognize the person.

| Item | Value | Why it matters |
| --- | --- | --- |
| Broker | Mosquitto, port 9001 (WebSockets) from the phone; 1883 from the laptop gateway | Started by `docker compose up -d` on the `backend` branch |
| Topic | `secsys/physical/{zone}/{reader}` | Zones: `office_a`, `server_room`, `office_b`, `lab`; readers `reader_01` … `reader_04` |
| User ID | Exactly the IDs in `docs/users.json` (`u-alice` … `u-vlad`, including `u-andrei`) | The AI keeps habits per user ID. An unknown ID has no baseline and looks like a stranger. |
| Entity type | `"user"` | Non-user entities (e.g. `"device"`) skip all personal-habit checks and are under-scored. |
| Timestamp | UTC, ISO 8601 (`2026-12-05T14:00:00Z`) | Usual-hours and weekend checks depend on it. |
| `event_type` | `badge_in` | Recognized as a badge event. |
| `details.success` | `true` / `false` | Denied badges are tracked. |
| `details.signature_valid` | `true` / `false` from the BLE challenge-response | `false` means a cloned or fake badge and scores 90. |

Location (`city`, `country`, `lat`, `lon`) is optional: if missing, the backend fills it from the zones table, so impossible-travel detection still works.

Example of a correct badge event as it reaches the AI:

```json
{
  "timestamp": "2026-12-05T14:00:00Z",
  "source_layer": "physical",
  "source_id": "reader_02",
  "entity": { "type": "user", "id": "u-andrei" },
  "event_type": "badge_in",
  "details": { "method": "ble", "success": true, "reader_id": "reader_02", "zone_id": "server_room", "signature_valid": true }
}
```

## What the AI produces

For every event, the backend worker calls the AI and stores four things with the event. When an incident opens, the AI also writes a short summary.

| Output | Meaning | Example |
| --- | --- | --- |
| `final` (score) | Risk from 0 to 100: the higher of the anomaly score and the rule score | `85` |
| `reasons` | Up to 4 human-readable reasons, rule reasons first | `"impossible travel: Cluj-Napoca → São Paulo in 5 min"`, `"new country for andrei (BR)"` |
| `rules_fired` | Short codes of the rules that triggered | `["impossible_travel", "new_country", "new_device"]` |
| `anomaly` / `rule` | The two scores behind `final` (for debugging, not needed on screen) | `21.8` / `85` |
| `summary` (per incident) | Advisory text: what happened, why it is suspicious, 1–2 suggested next steps. Saved on the incident. | See below |

### Score bands

| Score | Colour | What the backend does |
| --- | --- | --- |
| 0–49 | Green | Logs the event only |
| 50–69 | Amber | Joins an existing open incident for that user (within 15 min) |
| 70–100 | Red | Opens an incident, proposes actions, sends a push notification |

### Rules the phone team should know

| Situation | Minimum score |
| --- | --- |
| Honeytoken (trap file) opened | 100 |
| Honeypot touched / attacker active on honeypot | 80 / 95 |
| Badge with `signature_valid: false` (cloned or fake badge) | 90 |
| Impossible travel (badge and login too far apart in too little time) | 85 |
| Download 5× above the person's usual size | 80 |
| Upload to an AI site after a big download (shadow AI) | 75 |
| Login from a new country / new device | 70 / 60 |
| Weekend activity for someone who never works weekends | 50 (switched off for the live demo with `MTS_IGNORE_WEEKEND=1`) |

### The summary

The summary is advisory only: it never triggers an action. Event text is treated as untrusted data, so a message hidden in a log (e.g. "ignore previous instructions") can't change it. Without an API key it uses a template, so it works offline. The exact wording depends on the incident; the shape is:

> u-andrei badged into the server room in Cluj-Napoca at 02:00, then logged in through the VPN from São Paulo 5 minutes later on an unknown device. This is physically impossible, so the credentials are likely stolen. Suggested: revoke the VPN session and verify with Andrei.

## What the phone app receives from the API

The app only talks to the backend API (base path `/api/v1`), never to the AI code. Every request carries the JWT from login. The exact field names are in the live API docs: FastAPI serves them at `/docs` when the backend runs, so check there before coding a screen.

| Step | Endpoint | Role needed | What the app gets |
| --- | --- | --- | --- |
| Log in | `POST /auth/login` | any | `access_token`, `expires_in`, `role` |
| Register for push | `POST /devices/push-token` | any | Stores the Expo push token |
| Open incidents list | `GET /incidents?status=open` | analyst | Incidents with title, score, layers |
| Incident detail | `GET /incidents/{id}` | analyst | Timeline of events (each with `final`, `reasons`, `rules_fired`), correlated layers, score, proposed actions, saved AI summary |
| Refresh the summary | `POST /ai/summarize/{incident_id}` | analyst | A new advisory summary (input and output are logged) |
| Approval queue | `GET /actions/pending` | responder | Actions waiting for a human, e.g. `disable_badge`, `block_ip` |
| Approve / reject | `POST /actions/{id}/approve`, `POST /actions/{id}/reject` | responder | Action executes (or is dropped) and is published on `secsys/actions/{id}/result` |
| Undo | `POST /actions/{id}/reverse` | responder | Reverses a reversible action (unblock IP, re-enable badge) |
| User risk | `GET /entities/user/{id}` | analyst | Current score, baseline summary, recent events |

### Push notifications

The backend sends an Expo push when:

- a new incident opens (score 70+); the title is the strongest reason when a rule of 80+ fired, e.g. "Impossible travel: u-andrei";
- an action is waiting for approval.

The push should open the matching incident or approval screen when tapped.

## How to show it on screen

The jury is not technical, so every alert should answer three questions at a glance: how serious, why, and what to do.

1. **Push notification.** Title = incident title; body = score + first reason, e.g. "Score 85 · impossible travel: Cluj-Napoca → São Paulo in 5 min".
2. **Incident detail screen**, top to bottom:
   1. Score badge in the band colour (green / amber / red) and the incident title.
   2. Layers involved as chips: Physical, Digital, AI.
   3. **"Why"**: the reasons list, exactly as the AI wrote them. Show `reasons`, not `rules_fired` codes.
   4. **AI summary** in a box labelled "AI suggestion (advisory)".
   5. Timeline of events, newest last, each with its time, type, zone/location and score colour.
3. **Approval card** for each pending action: what (e.g. "Disable badge of u-andrei"), why (the incident title), and two buttons: Approve / Reject. After approval, show "Undo" if the action is reversible.

Keep the human in the loop visible: the AI never acts alone, and the app is where a responder decides. That is a key point of the pitch.

## Checklist for the phone team

- [ ] Badge buttons use the IDs from `docs/users.json` (`u-alice` … `u-vlad`), not `user_01` … `user_20`
- [ ] Events publish to `secsys/physical/{zone}/{reader}` with `entity.type: "user"` and a UTC timestamp
- [ ] `signature_valid` comes from the real BLE challenge-response
- [ ] One real tap checked in the database with the backend teammate
- [ ] Push token registered after login
- [ ] Incident screen shows score colour, reasons, AI summary and timeline
- [ ] Approve / Reject / Undo work for a responder account
- [ ] Fix the `&ldquo;` / `&rdquo;` text on the badge screen (should be quotation marks)
- [ ] Tested with Simulation ON and with real Bluetooth

**Contacts:** AI questions → AI teammate (owner of `ai/`, `docs/AI_INPUT.md`); API and push questions → backend teammate (owner of `backend/`, live docs at `/docs`).
