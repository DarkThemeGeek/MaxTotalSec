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

**Send events in time order.** The impossible-travel rule remembers each user's last
location. This memory is saved to `models/last_locations.json` after every update and
loaded again on first use, so it survives a restart. (Delete the file to start fresh.
Note: `python -m ai.model` (the demo) resets it.)

## Input fields

### Top level

| Field | Used for | If missing |
|---|---|---|
| `id` | Returned as `event_id` in `analyze_event` | `event_id` is `null` |
| `timestamp` | Hour of day, weekend, speed for impossible travel. **Must be ISO 8601 UTC** (e.g. `2026-12-05T02:00:00Z`). Converted to Romania time (Europe/Bucharest) before judging hours/weekends. | **Error**: required |
| `entity.id` | Which user's baseline to compare against (e.g. `u-andrei`, see `docs/users.json`) | Treated as `"unknown"`, compared to the all-users baseline |
| `event_type` | `badge_in` → `badge_swipe`, `vpn_login` → `login` (by the adapter); `honeytoken_access` → honeytoken rule | No mapping; honeytoken rule can still fire via `details.honeytoken` |
| `source_layer`, `source_id`, `severity`, `entity.type` | Not used by the AI | No effect |

### `details`

| Field | Used for | If missing |
|---|---|---|
| `size_mb` | `download_ratio` = MB ÷ user's average. Rule: ≥ 5× → at least **80** | Event is treated as "not a download" (ratio 0) |
| `device_id` (or `device`) | `new_device`: never seen for this user. Rule: → at least **60** | `new_device` = 0 (no rule) |
| `country` | `new_country`: never seen for this user. Rule: → at least **70** | `new_country` = 0 (no rule) |
| `lat`, `lon` | Impossible travel: distance from the user's last known location ÷ time > 900 km/h (jumps < 100 km ignored). Rule: → at least **85** | No travel check, and the last known location is not updated |
| `city` | Text in the impossible-travel reason | Shown as `?` |
| *(derived)* weekend | Weekend in Romania time + the user doesn't usually work weekends (< 2 weekend days in training). Rule: → at least **50** (amber, not an alert). Switched off by `MTS_IGNORE_WEEKEND=1`, see [Settings](#settings) | Uses `timestamp` only |
| `signature_valid` | `false` = cloned or fake badge. Rule: → at least **90** | No rule (only an explicit `false` fires) |
| `honeytoken` | `true` = bait file/credential touched. Rule: → **100** | No rule (unless `event_type` is `honeytoken_access`) |
| `reader_id` | Text in the invalid-signature reason | Shown as `reader` |
| `file` | Text in the honeytoken reason | Shown as `bait item` |
| `display_name` | Readable name in reasons ("Elena's average"). Learned from **training** events, so live events don't need it | Reasons use the user id |
| `zone_id` (→ `zone`), `success` (→ `result` granted/denied), `ip`, `method` | Converted / kept, **not used for scoring yet** | No effect |

### Learned per user during `train()` (the "baseline")

Usual active hours (an hour counts only if active on ≥ 2 different days), works weekends
(≥ 2 weekend days), average download MB, known devices, known countries, display name.

## Settings

Environment variables, read every time an event is scored (no restart needed).

| Variable | Default | Effect |
|---|---|---|
| `MTS_IGNORE_WEEKEND` | off | **Demo setting.** `1` = treat every event as a weekday when scoring: `is_weekend` and `unusual_weekend` become 0, so the weekend rule (50) and the "weekend …" reason never appear. Any other value, or not set = normal behaviour. Useful when the live demo happens on a weekend. Hours (e.g. 04:00) are still judged normally. |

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
