# Demo check – MaxTotalSec (5 Dec 2026, updated)

End-to-end check of the whole app on `main`, after merging `origin/backend` into `main`
(the merge is staged, **not committed yet**) and fixing the open problems.
All results below come from a real run on a Mac (Apple Silicon, Docker Desktop), started from the repository root.

## 1. Component status

| Component | Folder | Status | Owner | Still missing / notes |
|---|---|---|---|---|
| Behavioral AI | `ai/` | **works**: 8/8 test files pass, all scenarios scored correctly | B (AI) | – |
| Shadow-AI reason | `ai/rules.py`, `ai/summarize.py` | **works**: the reason names the site ("uploaded files to chatgpt.com"); always shown in the summary | B | – |
| Ingestion worker | `backend/worker/` | **works**: normalize, score, correlate, propose actions | D | – |
| API (FastAPI) | `backend/app/` | **works**: http://localhost:8000/docs | D | `GET /entities/{type}/{id}/baseline` (priority 2) |
| PostgreSQL | `db/init.sql` | **works**: 20 users `u-<name>`, 4 zones | D | – |
| MQTT (Mosquitto) | `mosquitto/` | **works**: 1883 + WebSockets 9001, reachable on the laptop's Wi-Fi IP | D | – |
| Console (React) | `console/` | **works**: http://localhost:3000 | D | – |
| Scenario scripts | `simulator/` | **works**: impossible_travel, insider, honeypot_scan | D | – |
| Phone app: users and zones | `mobile/src/config.ts` | **fixed**: `u-alice`…`u-vlad`; zones office_a/server_room/office_b/lab with reader_01…04 | C | – |
| Phone app: badge tap → MQTT | `mobile/src/services/` | **works**: verified with the app's own code; the event lands as `u-andrei`, `entity_type=user`, AI score 54 | C | Not yet tried on a real phone (no Node/phone during this check) |
| Phone app: control room | `mobile/src/screens/ControlRoomScreen.tsx` | **works**: login, pending approvals, incident (score, AI summary, timeline, reasons), approve/reject, all tested against the real API | C | Push notifications (`expo-notifications` + Expo project id) |
| Phone app: `&ldquo;` text | `mobile/` | **gone**: already removed in commit c1d7bea; the last entity (`&mdash;`) was replaced | C | – |
| Real honeypot | `honeypot/server.py` | **works**: fake SSH :2222 + fake admin page :8080 → incident + block_ip | A | The attacker IP shows as `192.168.65.1` (Docker Desktop hides the real IP) |
| BLE gateway | – | simulated inside the phone app (Expo Go) | C | Real BLE needs a development build (`mobile/README.md`) |
| Automated backend tests | – | none (the end-to-end check in `backend/CLAUDE.md` passes) | D | optional |
| Git | – | `origin/backend` merged into `main`, **staged but not committed**; the phone app and honeypot changes are not staged yet | everyone | `git add -A && git commit`, then push / PR |

### Merge notes (`origin/backend` → `main`)
- **27 backend commits** were merged.
- **Conflicts (12):**
  - `ai/*`, `tests/*`, `docs/AI_INPUT.md` and `backend/requirements.txt`: took the backend versions (the newer AI).
  - `CLAUDE.md`: took backend's (main's plus the Git rules section).
  - `.gitignore`: backend's, plus main's Expo/Node lines appended at the end.
  - `README.md`: backend's, plus a "Phone app" section.
- **Kept from main:** `mobile/`, `start-all.*` / `stop-all.*`, and the legacy `backend/physical_event_consumer.py` and `backend/README.md` (unused, safe to delete later).

## 2. End-to-end results (`MTS_IGNORE_WEEKEND=1`, 2026-12-05)

**Phone badge tap:** published with the app's own code to `secsys/physical/server_room/reader_02`.

| Column in `events` | Value |
|---|---|
| `entity_type` / `entity_id` | `user` / `u-andrei` |
| `source_id` | `reader_02` |
| `event_type` | `badge_in` |
| Location (added by the backend) | Cluj-Napoca |
| `risk_score` | **54** |
| Reason | "unusual hour for Andrei (18:16)" |

**Scenario 1 – Impossible travel:**
- **Scores:** badge 58 → VPN 85 ("impossible travel 10,512 km in 5 min", new country, new device).
- **Incident:** layers physical + digital.
- **Proposed:** revoke_session, disable_badge, block_ip.
- **Summary:** "revoke Andrei's active VPN session and force a password and MFA reset…"

**Scenario 2 – Insider + shadow AI:**
- **Scores:** login 58 → download 100 (28×) → upload **75 (shadow AI)** → honeytoken 100.
- **Summary, "Why it is suspicious":** "honeytoken accessed…; unusual hour…; **shadow AI: uploaded files to chatgpt.com 12 min after downloading 800 MB (28x user's average)**".
- **Summary, next step:** "…start an insider-threat review and **block uploads to AI websites for Elena** and review what was uploaded."

**Scenario 3 – Honeypot scan (simulated):**
- **Scores:** 80 → 95 (3 actions in 2 min, `cat /srv/app/.env`) → honeytoken 100.
- **Summary:** "block the IP 185.220.101.7 at the firewall and check whether it touched any real system and rotate the exposed secret". No insider advice.

**Live honeypot:** `nc localhost 2222`, log in as admin/admin, then `ls`, `cat .env`, `whoami`; plus `curl` on `/admin` and `/.env`.
- **Scores:** connect 80, login 80, each command **95**.
- **Incident:** "Attacker active on honeypot" with `block_ip` pending approval.
- **A real `ssh` client:** logged as a connect and disconnected.

**Phone control room** (the app's `api.ts` against the real API): login as responder → 5 pending actions → open incident → AI summary → **approve block_ip → executed**. Rejecting an already-decided action is refused correctly.

**Console and API:** http://localhost:3000 → 200, http://localhost:8000/docs → 200, and login through the console's proxy works.

**Normal traffic:** 98% of 2,757 normal events score under 50.

> **Important:** the AI remembers recent locations and downloads. Re-running a scenario **without Reset** gives wrong
> scores; for example, Andrei's badge-in scores 85, "São Paulo → Cluj", from the previous run. **Always click Reset first.**
> Reset clears the AI's short-term memory (worker log: "Demo reset: AI short-term memories cleared"); this was verified.

## 3. Demo script (~2 minutes of the 5-minute pitch)

**Before the pitch (10 minutes earlier, not on stage):**
```bash
cp .env.example .env              # once; leave ANTHROPIC_API_KEY empty = offline, predictable summaries
./start-mobile-docker.sh          # starts everything + the phone app server in Docker, prints the QR code
                                  # wait until: docker compose logs worker | grep "AI ready"
                                  # scan the QR code with Expo Go (phone on the same Wi-Fi as the laptop)
```
1. Open http://localhost:3000 and log in as **admin / admin123**, then click **Reset**.
2. On the phone:
   - Check that the "Event bus" field shows `ws://<laptop IP>:9001`.
   - Open **Control room** and log in as responder.
3. Start a screen recording (the fallback).

**On stage** (in the pitch order: physical → digital → AI):

| Time | Do | Say (short) |
|---|---|---|
| 0:00–0:15 | Show the empty console | "One control room for three layers: badges, network and our AI." |
| 0:15–0:35 | **Phone:** pick **Andrei**, door **Server Room**, PIN, tap **Authenticate**. The badge event appears live in the console. | "Physical layer: Andrei badges into the server room with a cryptographic BLE badge. The AI scores it right away." |
| 0:35–1:00 | Console: **Run scenario → impossible_travel**. Open the incident and click **Summarize**. | "Five minutes later, 'Andrei' logs in from São Paulo: 126,000 km/h. **Physical + digital in one incident.**" |
| 1:00–1:30 | **Run scenario → insider**. Open the incident. | "Elena, 23:30: 800 MB download, 28× her normal, **then uploads it to ChatGPT**: shadow AI, company data leaving through an AI tool. Then she opens our bait file: 100." |
| 1:30–1:50 | Terminal: `nc localhost 2222`, log in as admin/admin, `cat .env`. The incident appears. | "And outsiders? A real decoy server. The attacker gets in, steals a fake key, and we watch every command. Their text is treated as data, so a prompt injection can't fool our AI." |
| 1:50–2:00 | **Phone → Control room → Approve block_ip** | "Detect, deceive, block, with a human approving on their phone. Every decision is logged for NIS2 / DORA." |

If the phone or Wi-Fi fails, use the console buttons only: **Run scenario → honeypot_scan** instead of `nc`, and **Approve** in the console.

## 4. Architecture in plain words (for the pitch)

> Badge readers (our phone app), our decoy servers (honeypots) and the company network all send small messages
> ("Andrei badged in", "someone typed a command on the decoy server") to one message bus, **MQTT**.
> A **worker** turns every message into the same format and asks our **behavioral AI**: "is this normal for this
> person?" The AI knows each employee's habits (hours, devices, countries, download sizes) and adds hard rules for
> things that are always bad: someone in two countries at once, a fake file being opened, company data uploaded to an AI
> website. It returns a score from 0 to 100 with the reasons in plain words. Events from the same person or IP within
> 15 minutes become one **incident**, stored in **PostgreSQL** and pushed live to the **console**. The system only
> **proposes** actions (block IP, revoke session, disable badge); a person approves them in the console or on the phone,
> and everything is logged.

```
phone (BLE badge) ─┐
honeypot (2222/8080)┼─► MQTT ─► worker ─► AI score + reasons ─► PostgreSQL ─► API ─► console / phone
network events     ─┘                                                         └─► human approves actions
```

## 5. Fallback plan if something fails live

1. **Pre-recorded run:** record the full 2-minute demo beforehand (macOS: Cmd+Shift+5). If anything hangs more than 10 s, play it.
2. **Phone can't reach the laptop:** (campus Wi-Fi often blocks device-to-device traffic)
   - Switch both devices to a phone hotspot and type the new laptop IP in the "Event bus" field.
   - Or skip the phone and use the console buttons only.
3. **Console is down:** run the scenario scripts in the terminal and show `docker compose logs worker --tail 30`.
   ```bash
   docker compose run --rm worker python -m simulator.impossible_travel
   docker compose run --rm worker python -m simulator.insider
   docker compose run --rm worker python -m simulator.honeypot_scan
   ```
4. **Docker doesn't work at all:** show the AI on its own:
   ```bash
   .venv/bin/python -m ai.model
   .venv/bin/python -m tests.test_summarize
   ```
5. **No internet:** everything runs locally. Keep `ANTHROPIC_API_KEY` empty, so summaries use the offline template.
6. **Build at least once on the demo laptop beforehand,** and keep ≥ 10 GB free. A full disk corrupted Docker's images during this check.
7. **Wrong scores after a rehearsal:** click **Reset** (it clears the AI's short-term memory).
8. **Last resort:** keep screenshots of the three incidents and of http://localhost:8000/docs in the slides.
