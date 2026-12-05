"""Ingestion worker: listens on MQTT, runs every message through the pipeline.

Run:  python -m backend.worker.consumer   (docker-compose service "worker")

Outputs (for the API's WebSocket feed and anyone else listening):
    secsys/internal/events     every stored event, with its AI risk + reasons
    secsys/internal/incidents  every new or updated incident
    secsys/internal/actions    response actions the system proposes (pending human approval)
Push notifications go to the phone app for new incidents and new proposals.
"""

import json
import logging
import time

import paho.mqtt.client as mqtt
import psycopg

from backend.app import db
from backend.app.config import settings
from backend.app.repositories import push_tokens
from backend.app.services import actions, ingestion, push, scoring
from backend.app.services.normalizer import InvalidEvent

log = logging.getLogger("worker")

# Contract topics. NOT secsys/# : that would also catch our own outputs and actions.
INPUT_TOPICS = ["secsys/physical/#", "secsys/digital/#", "secsys/honeypot/#", "secsys/honeytoken/#"]
OUT_EVENTS = "secsys/internal/events"
OUT_INCIDENTS = "secsys/internal/incidents"
OUT_ACTIONS = "secsys/internal/actions"
CONTROL_RETRAIN = "secsys/control/retrain"   # published by POST /api/v1/risk/retrain
CONTROL_RESET = "secsys/control/reset"       # published by POST /api/v1/demo/reset


def _to_json(obj) -> str:
    return json.dumps(obj, default=str, ensure_ascii=False)   # default=str handles UUID/datetime


def _respond(conn, client, incident: dict) -> None:
    """Propose responses (pending approval) and notify the phone app."""
    try:
        proposed = actions.propose_for_incident(conn, incident)
        tokens = push_tokens.all_tokens(conn)
    except Exception:
        log.exception("Could not propose actions for incident %s", incident["id"])
        return
    for action in proposed:
        log.info("Proposed %s on %s (pending approval)", action["type"], action["target"])
        client.publish(OUT_ACTIONS, _to_json(action), qos=1)
    if incident.get("is_new"):
        push.notify(tokens, f"Incident (risk {incident['severity']})", incident["title"],
                    {"kind": "incident", "incident_id": str(incident["id"])})
    elif proposed:
        push.notify(tokens, "Approval needed", f"{len(proposed)} new action(s) for: {incident['title']}",
                    {"kind": "action_pending", "incident_id": str(incident["id"])})


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    scoring.init()
    state = {"conn": db.connect()}

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.error("MQTT connect failed: %s", reason_code)
            return
        for topic in INPUT_TOPICS + [CONTROL_RETRAIN, CONTROL_RESET]:
            client.subscribe(topic, qos=1)
        log.info("Connected to MQTT %s:%s, listening on %s", settings.mqtt_host, settings.mqtt_port, INPUT_TOPICS)

    def on_message(client, userdata, msg):
        if msg.topic == CONTROL_RESET:
            # Forget the AI's short-term memories (last locations, big downloads, honeypot activity)
            from ai.rules import reset_download_memory, reset_honeypot_memory, reset_travel_memory
            reset_travel_memory(); reset_download_memory(); reset_honeypot_memory()
            log.info("Demo reset: AI short-term memories cleared")
            return
        if msg.topic == CONTROL_RETRAIN:
            try:
                n = scoring.retrain(state["conn"])
                client.publish("secsys/internal/control", _to_json({"retrained": True, "events": n}), qos=1)
            except Exception:
                log.exception("Retrain failed, keeping the old model")
            return
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            log.warning("Dropped non-JSON message on %s", msg.topic)
            return
        try:
            event, incident = ingestion.ingest(state["conn"], msg.topic, payload)
        except InvalidEvent as exc:
            log.warning("Dropped invalid event on %s: %s", msg.topic, exc)
            return
        except psycopg.OperationalError:
            log.exception("Database connection lost, reconnecting (this message is lost)")
            state["conn"] = db.connect()
            return
        except Exception:
            log.exception("Failed to process message on %s", msg.topic)
            return

        if event is None:
            return
        log.info("%s %s %s risk=%s", event["entity"]["id"], event["event_type"],
                 event["timestamp"], event["risk_score"])
        client.publish(OUT_EVENTS, _to_json(event), qos=1)
        if incident:
            log.warning("INCIDENT %s severity=%s: %s", incident["id"], incident["severity"], incident["title"])
            client.publish(OUT_INCIDENTS, _to_json(incident), qos=1)
            _respond(state["conn"], client, incident)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mts-worker")
    client.on_connect = on_connect
    client.on_message = on_message

    while True:  # Mosquitto may still be starting
        try:
            client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=30)
            break
        except OSError as exc:
            log.warning("MQTT not reachable yet (%s), retrying...", exc)
            time.sleep(2)
    client.loop_forever()   # also reconnects automatically if the broker restarts


if __name__ == "__main__":
    main()
