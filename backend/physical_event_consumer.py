#!/usr/bin/env python3
"""
Physical Event Consumer for MaxTotalSec.

Subscribes to the MQTT event bus topic `sec/events/physical`, validates the
shared JSON event schema, writes every event to a SQLite event store, and
prints it live to stdout. The AI engine can then query the store (or the
JSONL file) to score physical-layer behavior.

Event schema (same as the phone app and the two-day plan):
    {
      "timestamp": "2026-12-05T10:34:51.123Z",
      "source_layer": "physical",
      "entity": {"type": "user" | "zone" | "device", "id": "user_01"},
      "event_type": "ble_auth" | "badge_swipe" | "door_open" | "camera_motion",
      "details": {...},
      "severity": "low" | "medium" | "high" | "critical"
    }

Usage:
    python physical_event_consumer.py --host 192.168.1.100 --port 1883
"""

import argparse
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

import paho.mqtt.client as mqtt

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
TOPIC = "sec/events/physical"
DB_PATH = Path(__file__).parent / "events.db"
JSONL_PATH = Path(__file__).parent / "physical_events.jsonl"

VALID_LAYERS = {"digital", "ai", "physical"}
VALID_SEVERITIES = {"low", "medium", "high", "critical"}


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
def init_db() -> None:
    """Create the events table if it does not exist."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp   TEXT NOT NULL,
                source_layer TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id   TEXT NOT NULL,
                event_type  TEXT NOT NULL,
                severity    TEXT,
                details     TEXT NOT NULL,
                received_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def validate_event(event: dict) -> bool:
    """Check the event follows the shared schema."""
    required = {"timestamp", "source_layer", "entity", "event_type", "details"}
    if not required.issubset(event):
        print(f"[INVALID] missing keys: {required - set(event)}")
        return False
    if event.get("source_layer") not in VALID_LAYERS:
        print(f"[INVALID] source_layer: {event.get('source_layer')}")
        return False
    entity = event.get("entity", {})
    if not isinstance(entity, dict) or "type" not in entity or "id" not in entity:
        print("[INVALID] entity must have type and id")
        return False
    if event.get("severity") and event["severity"] not in VALID_SEVERITIES:
        print(f"[INVALID] severity: {event.get('severity')}")
        return False
    return True


def store_event(event: dict) -> None:
    """Persist one event to both SQLite and a JSONL file."""
    received_at = datetime.utcnow().isoformat() + "Z"

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO events
                (timestamp, source_layer, entity_type, entity_id,
                 event_type, severity, details, received_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event["timestamp"],
                event["source_layer"],
                event["entity"]["type"],
                event["entity"]["id"],
                event["event_type"],
                event.get("severity", "low"),
                json.dumps(event["details"]),
                received_at,
            ),
        )
        conn.commit()

    with open(JSONL_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event) + "\n")


# ---------------------------------------------------------------------------
# AI-facing helpers
# ---------------------------------------------------------------------------
def query_events(limit: int = 100, entity_id: str | None = None) -> list[dict]:
    """
    Query stored events. The behavioral AI / correlation engine can import
    this function to fetch physical-layer events for scoring.
    """
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if entity_id:
            rows = conn.execute(
                "SELECT * FROM events WHERE entity_id = ? ORDER BY timestamp DESC LIMIT ?",
                (entity_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM events ORDER BY timestamp DESC LIMIT ?", (limit,)
            ).fetchall()

    return [
        {
            "timestamp": r["timestamp"],
            "source_layer": r["source_layer"],
            "entity": {"type": r["entity_type"], "id": r["entity_id"]},
            "event_type": r["event_type"],
            "severity": r["severity"],
            "details": json.loads(r["details"]),
        }
        for r in rows
    ]


def physical_risk_signal(entity_id: str, window_minutes: int = 10) -> dict:
    """
    Produce a simple risk signal the AI can combine with digital/AI signals:
      - count of events in the window
      - count of high/critical severity events
      - bool anomaly flag (any event with anomaly=True or success=False)
    """
    events = query_events(limit=500, entity_id=entity_id)
    cutoff = datetime.utcnow().timestamp() - window_minutes * 60

    recent = []
    for e in events:
        try:
            ts = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
        if ts >= cutoff:
            recent.append(e)

    high = sum(1 for e in recent if e["severity"] in {"high", "critical"})
    anomaly = any(
        e["details"].get("anomaly") is True or e["details"].get("success") is False
        for e in recent
    )

    return {
        "entity_id": entity_id,
        "window_minutes": window_minutes,
        "event_count": len(recent),
        "high_severity_count": high,
        "anomaly": anomaly,
        "risk_boost": min(1.0, high * 0.25 + (0.5 if anomaly else 0.0)),
    }


# ---------------------------------------------------------------------------
# MQTT callbacks
# ---------------------------------------------------------------------------
def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        print(f"[MQTT] Connected. Subscribing to {TOPIC}")
        client.subscribe(TOPIC, qos=1)
    else:
        print(f"[MQTT] Connect failed: {reason_code}")


def on_message(client, userdata, msg):
    try:
        event = json.loads(msg.payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        print(f"[INVALID JSON] {exc}")
        return

    if not validate_event(event):
        return

    store_event(event)
    sev = event.get("severity", "low")
    print(
        f"[EVENT] {event['timestamp']} "
        f"{event['event_type']:>16} "
        f"entity={event['entity']['type']}:{event['entity']['id']} "
        f"severity={sev} "
        f"details={json.dumps(event['details'])}"
    )

    # Show the AI-facing risk signal for user entities immediately.
    if event["entity"]["type"] == "user":
        signal = physical_risk_signal(event["entity"]["id"])
        print(f"[AI SIGNAL] {json.dumps(signal)}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="MaxTotalSec physical event consumer")
    parser.add_argument("--host", default="localhost", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--ws", action="store_true", help="Use MQTT over WebSocket")
    args = parser.parse_args()

    init_db()
    print(f"[STORE] SQLite: {DB_PATH}")
    print(f"[STORE] JSONL:  {JSONL_PATH}")

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"physical_consumer_{os.getpid()}",
    )
    if args.ws:
        client.transport = "websockets"
    client.on_connect = on_connect
    client.on_message = on_message

    path = "/mqtt" if args.ws else ""
    client.connect(args.host, args.port, keepalive=60)
    print(f"[MQTT] Connecting to {'ws://' if args.ws else 'mqtt://'}{args.host}:{args.port}{path}")
    client.loop_forever()


if __name__ == "__main__":
    main()
