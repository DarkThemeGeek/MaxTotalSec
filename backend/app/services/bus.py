"""MQTT publisher used by the API (actions results, manual ingest). Connects lazily, reconnects by itself."""

import json
import logging
import threading

import paho.mqtt.client as mqtt

from backend.app.config import settings

log = logging.getLogger(__name__)
_client: mqtt.Client | None = None
_lock = threading.Lock()


def _get() -> mqtt.Client:
    global _client
    with _lock:
        if _client is None:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mts-api-publisher")
            client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)
            client.loop_start()
            _client = client
        return _client


def publish(topic: str, payload: dict) -> None:
    try:
        _get().publish(topic, json.dumps(payload, default=str, ensure_ascii=False), qos=1)
    except Exception:
        log.exception("Could not publish to %s", topic)
