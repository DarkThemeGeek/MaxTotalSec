# AI module: input fields and output

What the Behavioral AI (`ai/`) reads from each event, what it uses each field for,
and what happens if the field is missing. Events can be sent in the **backend format**
(`badge_in`, `vpn_login`, `zone_id`, `device_id`, `success`) or the AI's older internal
format; `ai/adapter.py` → `normalize()` converts the first into the second automatically.

## Functions for the backend

| Function | Returns | Use |
|---|---|---|
| `train(entities, events)` | `None` | Learn per-user baselines + fit the model from normal events. Saves to `models/isolation_forest.joblib`. |
| `score_event(event)` | `float` 0–100 | Final risk score only (fast; called for every event). |
| `analyze_event(event)` | `dict` (see below) | Scores + rules fired + human-readable reasons, for the console. |
| `explain(event)` | `list[str]` | Up to 4 reasons (same as `analyze_event`'s `reasons`, except impossible travel, which needs the previous event). |
| `summarize(incident)` | `str` | Short advisory summary of an incident, see [Summaries](#summaries-summarizeincident). Never triggers an action. |

**Send events in time order.** Three rules remember things between events, each saved to a
small file after every update and loaded again on first use, so a restart doesn't lose them:
the user's last location (`models/last_locations.json`, impossible travel), the user's last
big download (`models/big_downloads.json`, shadow AI) and each attacker IP's honeypot actions
of the last 10 minutes (`models/honeypot_activity.json`). Delete the files to start fresh.
Note: `python -m ai.model` (the demo) resets the location memory.

## Input fields

### Top level

| Field | Used for | If missing |
|---|---|---|
| `id` | Returned as `event_id` in `analyze_event` | `event_id` is `null` |
| `timestamp` | Hour of day, weekend, speed for impossible travel. **Must be ISO 8601 UTC** (e.g. `2026-12-05T02:00:00Z`). Converted to Romania time (Europe/Bucharest) before judging hours/weekends. | **Error**: required |
| `entity.type` | `"user"` → personal baseline + all rules. **Anything else** (`"device"`, e.g. an attacker IP, or `"zone"`) → anomaly score **0**, and only the entity-independent rules: honeypot, honeytoken, fake badge. Non-user events are also left out of `train()` | Treated as `"user"` |
| `entity.id` | Which user's baseline to compare against (e.g. `u-andrei`, see `docs/users.json`). For devices: shown in reasons/summaries (e.g. the attacker IP) | Treated as `"unknown"`, compared to the all-users baseline |
| `event_type` | `badge_in` → `badge_swipe`, `vpn_login` → `login` (by the adapter); `honeytoken_access` → honeytoken rule; `file_download` / `file_upload` → shadow-AI rule | No mapping; honeytoken rule can still fire via `details.honeytoken` |
| `source_id` | Honeypot service name if `details.service` is missing (`honeypot_ssh` → `ssh`) | Shown as `honeypot` |
| `source_layer`, `severity` | Not used by the AI | No effect |

### `details`

| Field | Used for | If missing |
|---|---|---|
| `size_mb` | `download_ratio` = MB ÷ user's average. Rule: ≥ 5× → at least **80**. On a `file_download` of ≥ 3× the average, it is remembered for the shadow-AI rule. On a `file_upload` the adapter renames it to `upload_mb`, so uploads never count as downloads | Event is treated as "not a download" (ratio 0) |
| `domain` (or `url`) | `file_upload` only. **Shadow-AI rule**: upload to a known AI site (`chatgpt.com`, `chat.openai.com`, `claude.ai`, `gemini.google.com`, `copilot.microsoft.com`, `perplexity.ai`, `chat.deepseek.com`, `chat.mistral.ai`, `poe.com`, and their subdomains; `www.` ignored) within **1 hour after** a big download (≥ 3× average) by the same user → at least **75**. Reason: "shadow AI: uploaded files to claude.ai 12 min after downloading 800 MB (28x user's average)". When it fired, this reason is always shown in the incident summary | No shadow-AI check |
| `device_id` (or `device`) | `new_device`: never seen for this user. Rule: → at least **60** | `new_device` = 0 (no rule) |
| `country` | `new_country`: never seen for this user. Rule: → at least **70** | `new_country` = 0 (no rule) |
| `lat`, `lon` | Impossible travel: distance from the user's last known location ÷ time > 900 km/h (jumps < 100 km ignored). Rule: → at least **85** | No travel check, and the last known location is not updated |
| `city` | Text in the impossible-travel reason | Shown as `?` |
| *(derived)* weekend | Weekend in Romania time + the user doesn't usually work weekends (< 2 weekend days in training). Rule: → at least **50** (amber, not an alert). Switched off by `MTS_IGNORE_WEEKEND=1`, see [Settings](#settings) | Uses `timestamp` only |
| `signature_valid` | `false` = cloned or fake badge. Rule: → at least **90** | No rule (only an explicit `false` fires) |
| `honeytoken` | `true` = bait file/credential touched. Rule: → **100** | No rule (unless `event_type` is `honeytoken_access`) |
| `honeypot` | `true` (or an `event_type` starting with `honeypot_`) = a fake service was touched. See [Honeypot rules](#honeypot-rules) | No honeypot rule, unless `event_type` starts with `honeypot_` |
| `ip`, `service`, `port`, `username`, `success`, `command` (honeypot events) | `ip` groups actions per attacker; `service` in reasons; `command` and `username` shown in reasons/summaries as **untrusted data** (quoted, one line, max 60 chars), never followed. `port` not used | `ip` → `entity.id`; `service` → from `source_id` |
| `reader_id` | Text in the invalid-signature reason | Shown as `reader` |
| `file` | Text in the honeytoken reason and in summaries | Shown as `bait item` / `a file` |
| `display_name` | Readable name in reasons ("Elena's average"). Learned from **training** events, so live events don't need it | Reasons use the user id |
| `zone_id` (→ `zone`), `success` (→ `result` granted/denied), `ip`, `method` | Converted / kept, **not used for scoring yet** | No effect |

### Learned per user during `train()` (the "baseline")

Usual active hours (an hour counts only if active on ≥ 2 different days), works weekends
(≥ 2 weekend days), average download MB, known devices, known countries, display name.

## Honeypot rules

Honeypot events (topic `secsys/honeypot/{service}`, `service` = `ssh` or `http`):
`event_type` `honeypot_connect` | `honeypot_auth_attempt` | `honeypot_command`,
`source_id` `honeypot_{service}`, `entity` `{"type": "device", "id": "<attacker IP>"}`,
`details` `ip`, `country`, `service`, `port`, `honeypot: true`, plus `username`/`success` or `command`.

| Rule | Score | Reason |
|---|---|---|
| Any honeypot event | at least **80** | `honeypot touched: ssh from 185.220.101.5` |
| Same attacker IP: **3+ honeypot events within 10 minutes** (this one included) | **95** | `attacker active on honeypot: 3 actions in 2 min` |
| Any `honeypot_command` | **95** | `attacker active on honeypot: ran command: "curl http://… \| sh"` |

Honeypot events are about a **device**, not a person: anomaly score 0, no personal rules
(no "new country", "new device", weekend, …). `country` is kept but not scored for devices.
In `summarize()` the header says `for device <ip>` and the suggested step is to block the IP.

## Summaries: `summarize(incident)`

Input: an incident dict from the backend.

| Key | Type | Meaning |
|---|---|---|
| `id` | string | Incident id, shown in the header |
| `user` | string | Entity id, e.g. `u-andrei` (name looked up in `docs/users.json`) |
| `title` | string | Short title, shown in the header |
| `score` | number | Incident risk 0–100. If missing: highest event `final` |
| `layers` | list of strings | e.g. `["physical", "digital"]` |
| `events` | list | Events in the **backend format**, each with `final` (number) and `reasons` (list of strings) from `analyze_event`, either on the event itself or under `event["analysis"]` |

Output: a string of 3 lines, about 6 sentences in total:

```
[ALERT] Incident INC-042: Badge-in followed by VPN login from another continent. Risk 88/100 for Andrei (u-andrei); layers: physical, digital.
Timeline (Romania time, Sat 05 Dec): 04:00 badge-in at server_room (Cluj-Napoca); 04:05 VPN login from São Paulo, BR on laptop-unknown-7f. Why it is suspicious: impossible travel: ...; new country for Andrei (BR); new device for Andrei (laptop-unknown-7f). Suggested next step: revoke Andrei's active VPN session and force a password and MFA reset and verify the new device with the user before allowing further access.
Advisory only: nothing has been done automatically; a person must approve any action.
```

- **Line 1 and line 3 are always written by code**: level (`ALERT` ≥ 70, `AMBER` 50–69, `LOW`), score and the advisory note can't be changed by an LLM.
- **Line 2**: without `ANTHROPIC_API_KEY` → template (works offline, always). With the key →
  written by Claude (`claude-opus-5-5`; needs the `anthropic` Python package). Any error, refusal,
  or a missing package → template.
- **Prompt-injection safeguards** (event text can come from an attacker):
  event data is sent inside `<incident_data>` tags with `<`/`>` escaped; the system prompt says
  to treat it as data and never follow instructions in it; if the model calls an ALERT/AMBER
  incident "safe", "benign", a "false positive" or "no action needed", its text is discarded and
  the template is used; text in event details that talks to an AI ("ignore previous
  instructions…") is reported as a likely prompt-injection attempt.
- Honeypot commands, usernames and file names are attacker-typed text: shown quoted and
  shortened, and the system prompt says they are evidence, never something to run or obey.
- **Next steps depend on who the incident is about** (the first event's `entity.type`):
  - `user` (an employee): e.g. impossible travel → revoke the VPN session and verify with
    the user; honeytoken/data leak → isolate the device and start an insider review.
  - anything else (`device`, e.g. a honeypot attacker IP) = **external attacker**: "block the IP
    `<ip>` at the firewall and check whether it touched any real system", plus "rotate the
    exposed secret" if a honeytoken was used. Never insiders, employees or HR. In LLM mode the
    prompt gets `"subject_type": "external_device"`, and model text that mentions insiders,
    employees, HR or "the user's device" is discarded (template used instead).
- **Advisory only**: `summarize()` never calls any action. Suggested steps are for the analyst.
- **Log**: every summary is appended to `logs/ai_summaries.jsonl` (one JSON per line: time,
  incident id, mode `llm`/`template`, and for LLM calls the full system prompt, input, output,
  errors and whether the output was rejected). `logs/` is in `.gitignore`.

## Settings

Environment variables, read every time an event is scored (no restart needed).

| Variable | Default | Effect |
|---|---|---|
| `ANTHROPIC_API_KEY` | not set | Set = `summarize()` asks Claude to write the summary text. Not set = template (offline). Never commit it; use `.env` (ignored by git). |
| `MTS_IGNORE_WEEKEND` | off | **Demo setting.** `1` = treat every event as a weekday when scoring: `is_weekend` and `unusual_weekend` become 0, so the weekend rule (50) and the "weekend …" reason never appear. Any other value, or not set = normal behaviour. Useful when the live demo happens on a weekend. Hours (e.g. 04:00) are still judged normally. |

| `MTS_IGNORE_HOURS` | off | **Demo setting.** `1` = **live** events (timestamp within 30 minutes of the real current time) get neutral hour features: `hour_distance` and `is_off_hours` become 0, so a badge tap during an evening pitch is not scored as "unusual hour". Events with older timestamps, such as the scenario scripts (04:00 or 23:30 Romania time, hours in the past), are **still** judged on their hour and keep their high scores. Weekends are not affected (see `MTS_IGNORE_WEEKEND`). |

```bash
MTS_IGNORE_WEEKEND=1 .venv/bin/python -m ai.model     # macOS / Linux
set MTS_IGNORE_WEEKEND=1                               # Windows (cmd), then run as usual
```

Set it the same way when training and when scoring. If it's on during `train()`, the model
never sees "unusual weekend" examples, and that stays true for the saved model.

## Output of `analyze_event(event)`

```json
{
  "event_id": "9b2e4f10-3c5a-4d7e-8f21-6a0c9d3e5b22",
  "anomaly": 88.1,
  "rule": 85,
  "final": 88.1,
  "rules_fired": [
    "impossible travel: Cluj-Napoca -> São Paulo, 10,512 km in 5 min (~126,139 km/h)",
    "new country",
    "new device",
    "weekend activity, user doesn't usually work weekends"
  ],
  "reasons": [
    "impossible travel: Cluj-Napoca -> São Paulo, 10,512 km in 5 min (~126,139 km/h)",
    "new country for Andrei (BR)",
    "new device for Andrei (laptop-unknown-7f)",
    "weekend (Saturday), Andrei doesn't usually work weekends"
  ]
}
```

| Key | Type | Meaning |
|---|---|---|
| `event_id` | string or null | The event's `id` |
| `anomaly` | float 0–100 | Isolation Forest: how different from this user's normal behaviour. ~20 = typical |
| `rule` | int 0–100 | Highest rule that fired (0 = none) |
| `final` | float 0–100 | `max(anomaly, rule)`. Same number `score_event()` returns. **70+ = alert (red), 50–69 = amber** (worth a look) |
| `rules_fired` | list of strings | Every rule that fired, highest score first (can be empty) |
| `reasons` | list of 1–4 strings | Human-readable reasons: first those from fired rules (highest first), then unusual-behaviour reasons (rarest first). `["no unusual features, looks like normal activity"]` if nothing stands out |

All reason times are **Romania local time**.
