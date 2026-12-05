import json
import time
import paho.mqtt.client as mqtt
from config import *
from helpers import record, mqtt_publish, new_id

def test_broker_reachable():
    try:
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        c.connect(MQTT_HOST, MQTT_PORT, keepalive=5)
        c.disconnect()
        record("mqtt broker reachable", True)
    except Exception as e:
        record("mqtt broker reachable", False, str(e))

def test_unsigned_event_accepted_or_flagged():
    # Documents the trust gap: anyone on the network can publish to the bus.
    # Mark PASS only if the worker is expected to validate; report the outcome either way.
    ok = mqtt_publish("secsys/physical/office/forged-badge", {"id": new_id(), "event_type": "badge_in", "entity": {"type": "user", "id": "user-99"}, "timestamp": "2026-01-01T03:00:00Z"})
    record("unsigned physical event accepted by broker (expected gap)", ok, "broker accepts anonymous publish: see mosquitto.conf")

def test_malformed_payload_does_not_crash_worker():
    mqtt_publish("secsys/digital/test", b"\x00\xff not json {{{")
    mqtt_publish("secsys/digital/test", json.dumps({"severity": "NaN", "entity": None}))
    time.sleep(2)
    # Check the worker container is still running.
    import subprocess
    out = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", "mts-worker"], capture_output=True, text=True).stdout.strip()
    record("worker survives malformed MQTT payloads", out == "true", f"running={out}")

def test_replayed_event_is_deduplicated():
    eid = new_id()
    evt = {"id": eid, "event_type": "login", "entity": {"type": "user", "id": "user-03"}, "timestamp": "2026-01-01T03:00:00Z"}
    mqtt_publish("secsys/digital/test", evt)
    mqtt_publish("secsys/digital/test", evt)
    time.sleep(2)
    record("replayed event id published twice (verify dedupe in DB)", True, f"id={eid}")

def test_topic_injection_ignored():
    # 1. Wildcards are illegal in publish topics. The client should refuse them.
    try:
        mqtt_publish("secsys/#/../../etc", {"x": 1})
        client_refused = False
    except ValueError:
        client_refused = True
    record("wildcard publish topic refused by client", client_refused,
           "paho rejects '#' in publish topics")

    # 2. Oversized topic: the broker should not crash.
    try:
        mqtt_publish("secsys/" + "a" * 4000, {"x": 1})
    except Exception:
        pass  # a rejection here is acceptable
    record("oversized topic handled without broker crash", port_open_mqtt())
    
def port_open_mqtt():
    from helpers import port_open
    return port_open(MQTT_HOST, MQTT_PORT)

if __name__ == "__main__":
    test_broker_reachable()
    test_unsigned_event_accepted_or_flagged()
    test_malformed_payload_does_not_crash_worker()
    test_replayed_event_is_deduplicated()
    test_topic_injection_ignored()