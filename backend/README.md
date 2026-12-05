# MaxTotalSec Backend — Physical Event Consumer (legacy)

> The current phone app is Bluetooth-only and does not publish MQTT events.
> This consumer is kept for reference and is not started by `start-all.sh`.

This is the bridge between the phone app and the security AI. It subscribes to
the MQTT event bus, validates each event, stores it, and exposes it to the AI
engine.

```
Phone (Bluetooth auth) ──MQTT──> Mosquitto ──MQTT──> physical_event_consumer.py
                                                          │
                                                          ├──> events.db (SQLite)
                                                          ├──> physical_events.jsonl
                                                          └──> AI risk signal (stdout)
```

## Run it

```bash
cd backend
pip install -r requirements.txt

# Raw MQTT (default Mosquitto port 1883)
python physical_event_consumer.py --host 192.168.1.100 --port 1883

# MQTT over WebSocket (port 9001)
python physical_event_consumer.py --host 192.168.1.100 --port 9001 --ws
```

Replace `192.168.1.100` with the IP of the machine running Mosquitto.

## Live data output

Every event from the phone prints to the console and is written to
`physical_events.jsonl` (one JSON object per line — easy to `tail -f`):

```
[MQTT] Connected. Subscribing to sec/events/physical
[EVENT] 2026-12-05T10:34:51.123Z     ble_auth entity=user:user_01 severity=low details={"reader_id": "reader_01", "success": true, "method": "ble"}
[AI SIGNAL] {"entity_id": "user_01", "event_count": 1, "high_severity_count": 0, "anomaly": false, "risk_boost": 0.0}
[EVENT] 2026-12-05T10:35:02.456Z badge_swipe entity=user:user_01 severity=low details={"zone_id": "zone_01", "reader_id": "reader_01", "success": true}
[EVENT] 2026-12-05T10:36:10.789Z badge_swipe entity=user:user_01 severity=high details={"zone_id": "zone_02", "anomaly": true, "reason": "Out-of-hours badge swipe (demo)"}
[AI SIGNAL] {"entity_id": "user_01", "event_count": 3, "high_severity_count": 1, "anomaly": true, "risk_boost": 0.75}
```

## How the AI reads it

Two options:

### 1. Import the helper functions directly

```python
from physical_event_consumer import query_events, physical_risk_signal

# Get the last 100 physical events (optionally for one user)
events = query_events(limit=100, entity_id="user_01")

# Get a ready-made risk signal for correlation with the behavioral model
signal = physical_risk_signal("user_01", window_minutes=10)
# {'event_count': 3, 'high_severity_count': 1, 'anomaly': True, 'risk_boost': 0.75}
```

Combine `risk_boost` with the Isolation Forest anomaly score from the
behavioral AI. If both are elevated in the same time window, raise the
incident severity — exactly the correlation step from Day 2.

### 2. Read the JSONL file

```bash
tail -f physical_events.jsonl
```

Each line is one event in the shared schema, so the AI pipeline can consume it
as a stream.

## SQLite schema

`events.db` table `events`:

| column | description |
|---|---|
| `timestamp` | event time (ISO 8601, from phone) |
| `source_layer` | `physical` |
| `entity_type` / `entity_id` | `user` / `zone` / `device` and its id |
| `event_type` | `ble_auth`, `badge_swipe`, `door_open`, `camera_motion` |
| `severity` | `low`, `medium`, `high`, `critical` |
| `details` | JSON blob (reader_id, zone_id, success, anomaly, reason...) |
| `received_at` | when the backend received it |

## Event types published by the phone

| event_type | when | default severity |
|---|---|---|
| `ble_auth` | Bluetooth challenge-response completes (success or fail) | `low` / `high` on fail |
| `badge_swipe` | User taps Badge Swipe on a zone | `low` |
| `door_open` | User taps Open Door | `low` |
| `camera_motion` | User taps Camera Motion | `medium` |
| `badge_swipe` (anomaly) | User taps Anomalous Access | `high` |

## Demo tip

Run this consumer in a terminal you can keep visible during the demo. As you
tap buttons in the phone app, events appear live with their AI risk signal —
this is the "interaction between phone and backend" that the AI checks.
