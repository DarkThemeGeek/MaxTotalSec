"""Small helper to publish events to the MQTT bus (used by the scenario scripts)."""

import json
import os
import time

import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))


def publish_all(messages: list[tuple[str, dict]], pause: float = 1.0) -> None:
    """Publish (topic, event) pairs in order, with a pause so they're processed in order."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"mts-sim-{os.getpid()}")
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
    client.loop_start()
    for topic, event in messages:
        info = client.publish(topic, json.dumps(event, ensure_ascii=False), qos=1)
        info.wait_for_publish()
        print(f"-> {topic}: {event['entity']['id']} {event['event_type']} at {event['timestamp']}")
        time.sleep(pause)
    client.disconnect()
    client.loop_stop()
