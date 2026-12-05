# Demo check – MaxTotalSec (5 Dec 2026, rehearsal at 19:02 Romania time)

Full rehearsal on `main`: everything started from the repository root with Docker. The steps:
1. **Reset**, then one **live phone badge tap**.
2. The **3 scenarios from the console buttons**.
3. **Approvals** from the console and from the phone app.

The run used the same requests the console and phone send. The phone app's own code sent them, to the laptop's Wi-Fi IP.

## 1. Component status

| Component | Folder | Status | Owner | Still missing / notes |
|---|---|---|---|---|
| Behavioral AI | `ai/` | **works**: 8/8 test files pass | B (AI) | – |
| Shadow-AI reason | `ai/` | **works**: "uploaded files to chatgpt.com" always in the summary | B | – |
| Demo setting `MTS_IGNORE_HOURS` | `ai/features.py`, `docker-compose.yml` | **works**, ON for the worker: a live tap at 19:02 scored **22** (was ~54 "unusual hour"); scenario night events still 58–100 | B | Default off in code; on in compose for the evening pitch |
| Ingestion worker | `backend/worker/` | **works** | D | – |
| Proposed actions | `backend/app/services/actions.py` | **fixed**: per incident type (see below); private IPs (incl. Docker 172.x) are never proposed for blocking | D | – |
| Approvals (console) | `console/` | **works**: approve → executed, reject → rejected; Reject now asks for confirmation | D | – |
| Approvals (phone) | `mobile/` Control room | **works**: approve → executed; double decision refused; Reject asks for confirmation | C | Push notifications not done (list refreshes every 10 s) |
| API (FastAPI) | `backend/app/` | **works**: http://localhost:8000/docs | D | `GET /entities/{type}/{id}/baseline` (priority 2) |
| PostgreSQL, MQTT | `db/`, `mosquitto/` | **works** | D | – |
| Console (React) | `console/` | **works**: http://localhost:3000, "Awaiting approval" = 6 after the 3 scenarios | D | – |
| Scenario scripts | `simulator/` | **works**: insider now starts with a late badge-in → **PHYSICAL + DIGITAL** | D | – |
| Phone app (badge tap → MQTT) | `mobile/` | **works**: tap lands as `u-andrei`, `entity_type=user`, scored by the AI | C | Not yet tried on a physical phone during this check |
| Phone app as a web app | `mobile/Dockerfile`, `mobile/nginx.conf`, `./start-mobile-docker.sh` | **works on the laptop**: production build served on :8090. Page, `/api` login and a `/mqtt` badge tap all verified through port 8090. **No Expo Go, nothing to install on the phone** | C | Not yet opened on a physical phone: the campus Wi-Fi (10.151.x) likely blocks phone → laptop. Use a hotspot or `./start-tunnel.sh` |
| Public link (backup) | `tunnel` service (profile), `./start-tunnel.sh` | ready, **off by default**, not started during this check | C / D | While running, anyone with the link can use the phone app; stop with `docker compose stop tunnel` |
| Real honeypot | `honeypot/` | **works**: fake SSH :2222, fake admin page :8080 | A | Attacker IP shows as `192.168.65.1` (Docker Desktop hides the real source address) |

### Why "Awaiting approval" showed 0 before
The worker **was** proposing actions. At 16:43 the phone's Control room rejected all 5 of them within 2 seconds:
- The API log shows a login as `responder`, then 5 × `reject`, each followed by the screen's own list refresh.
- After each decision the list refreshes and the next action moves under your finger, so fast taps reject several actions.
- **Fix:** Reject now needs a confirmation, on the phone and in the console. Approve stays one tap.

### Proposed actions per incident (all `pending_approval`, a person decides)
| Incident | Proposed |
|---|---|
| Impossible travel | `revoke_session` ("revoke the VPN session and verify with the user"), `disable_badge` (physical layer), `block_ip` (external IP) |
| Insider / honeytoken / shadow AI | `revoke_session` + `disable_badge` (also when there is no badge event) |
| Honeypot / outside attacker | `block_ip` |

## 2. Rehearsal results

**Live phone tap (19:02 Romania time):** Andrei → Server Room, published by the app's code to `ws://10.151.40.110:9001`.
- **Stored as:** `user u-andrei`, `reader_02`.
- **Risk:** **22**, "no unusual features, looks like normal activity". No incident, as expected.

**Scenario 1 – Impossible travel (console button):**
- **Events and scores:**
  - badge_in Server Room, 04:00: **58** (unusual hour)
  - vpn_login São Paulo, 04:05: **85** (impossible travel 10,512 km in 5 min, new country, new device)
- **Incident:** risk 85, **PHYSICAL + DIGITAL**.
- **Proposed:** revoke_session, disable_badge, block_ip 200.147.67.142.
- **AI summary:** "…Suggested next step: revoke Andrei's active VPN session and force a password and MFA reset…"
- **Approval in the console:** revoke_session → **executed**; block_ip → **rejected** (after the confirmation).

**Scenario 2 – Insider + shadow AI (console button):**
- **Events and scores:**
  - badge_in Office B, 23:27: **58**
  - vpn_login, 23:30: **58**
  - download of 800 MB, 28×: **100**
  - upload to chatgpt.com: **75** (shadow AI)
  - honeytoken: **100**
- **Incident:** risk 100, **PHYSICAL + DIGITAL**.
- **Proposed:** revoke_session, disable_badge.
- **AI summary:** "…honeytoken accessed…; **shadow AI: uploaded files to chatgpt.com 12 min after downloading 800 MB** … Suggested next step: …start an insider-threat review and **block uploads to AI websites for Elena**…"
- **Approval:** left pending, so you can approve it live.

**Scenario 3 – Honeypot scan (console button):**
- **Events and scores:**
  - connect: **80**
  - auth attempts: 80 → **95** (3 actions in 2 min)
  - `cat /srv/app/.env`: **95**
  - http `/admin`: **95**
  - fake AWS key used: **100**
- **Incident:** risk 100, device 185.220.101.7.
- **Proposed:** block_ip.
- **AI summary:** "…block the IP 185.220.101.7 at the firewall and check whether it touched any real system and rotate the exposed secret."
- **Approval from the phone app's code:** approve → **executed**. A second decision is refused ("action is executed, not pending_approval").

**Tests:** 8/8 AI test files pass. The phone app passes the TypeScript type check.

> **Always click Reset before running a scenario again.** The AI remembers recent locations and downloads; Reset clears that memory.

## 3. Demo script (~2 minutes of the 5-minute pitch, after 18:30)

**Before the pitch (10 minutes earlier):**
```bash
./start-mobile-docker.sh          # everything in Docker, prints a QR code for http://<laptop IP>:8090
```
1. Scan the QR code with the **phone camera**. The app opens in the browser; nothing to install.
   - If it doesn't load, the Wi-Fi blocks phone → laptop. Put the laptop on the phone's hotspot and run the script again.
   - Or run `./start-tunnel.sh` for a public https link, and stop it after the demo with `docker compose stop tunnel`.
2. Open http://localhost:3000 and log in as **admin / admin123**, then click **Reset**.
3. On the phone, open **Control room** and log in as responder.
4. Start a screen recording (the fallback).

| Time | Do | Say (short) |
|---|---|---|
| 0:00–0:15 | Show the empty console | "One control room for three layers: badges, network and our AI." |
| 0:15–0:30 | **Phone:** Andrei → Server Room → PIN → **Authenticate**. The tap appears in the console, scored low. | "Physical layer: a cryptographic BLE badge. A normal tap scores low: the AI knows Andrei's habits." |
| 0:30–0:55 | Console: **Run scenario → impossible_travel**. Open the incident and click **Summarize**. | "Now 'Andrei' logs in from São Paulo five minutes after badging in at 04:00. 126,000 km/h. **Physical + digital in one incident.**" |
| 0:55–1:25 | **Run scenario → insider**. Open the incident. | "Elena badges into the empty office at 23:27, downloads 800 MB, 28× her normal, **uploads it to ChatGPT**: shadow AI. Then she opens our bait file: 100." |
| 1:25–1:45 | Terminal: `nc localhost 2222`, log in as admin/admin, `cat .env` (or **Run scenario → honeypot_scan**) | "Outsiders hit our decoy server. We watch every command; their text is treated as data, so prompt injection can't fool the AI." |
| 1:45–2:00 | **Phone → Control room → Approve** block_ip / disable_badge | "Detect, deceive, block, with a human approving on their phone. Every decision is logged for NIS2 / DORA." |

## 4. Architecture in plain words (for the pitch)

> Badge readers (our phone app), decoy servers (honeypots) and the company network send small messages to one message
> bus, **MQTT**. A **worker** puts every message in the same format and asks our **behavioral AI**: "is this normal for
> this person?" The AI knows each employee's habits (hours, devices, countries, download sizes) and adds hard rules for
> things that are always bad: someone in two countries at once, a bait file opened, company data uploaded to an AI website.
> It gives a score from 0 to 100 with the reasons in plain words. Events from the same person or IP within 15 minutes
> become one **incident** in **PostgreSQL**, shown live in the **console**. The system only **proposes** actions (block
> IP, revoke session, disable badge); a person approves them in the console or on the phone, and everything is logged.

```
phone (BLE badge)   ─┐
honeypot (2222/8080) ┼─► MQTT ─► worker ─► AI score + reasons ─► PostgreSQL ─► API ─► console / phone
network events      ─┘                                                          └─► human approves actions
```

## 5. Fallback plan if something fails live

1. **Pre-recorded run:** if anything hangs for more than 10 s, play the recording.
2. **Phone can't reach the laptop:**
   - Switch the laptop to the phone's hotspot and run `./start-mobile-docker.sh` again (the new IP goes into the QR code).
   - Or run `./start-tunnel.sh` (public https link on any network; stop it with `docker compose stop tunnel`).
   - Or skip the phone and use the console buttons, approving in the console.
3. **Console is down:** run the scenarios in the terminal and show the worker log.
   ```bash
   docker compose run --rm worker python -m simulator.insider
   docker compose logs worker --tail 30
   ```
4. **Docker doesn't work at all:** `.venv/bin/python -m ai.model` shows the AI on its own.
5. **No internet:** everything runs locally. Keep `ANTHROPIC_API_KEY` empty, so summaries use the offline template.
6. **Wrong scores after a rehearsal:** click **Reset**.
7. **Keep ≥ 10 GB disk free.** A full disk corrupted Docker's images earlier today.
