"""Live feed for the console: MQTT (worker outputs + action results) -> WebSocket clients.

The worker publishes on secsys/internal/{events,incidents,actions}; action results come on
secsys/actions/{id}/result. Each WebSocket client receives JSON like:
    {"type": "event" | "incident" | "action", "data": {...}}
"""

import asyncio
import json
import logging

import paho.mqtt.client as mqtt
from fastapi import WebSocket

from backend.app.config import settings

log = logging.getLogger(__name__)

TOPIC_TYPES = {
    "secsys/internal/events": "event",
    "secsys/internal/incidents": "incident",
    "secsys/internal/actions": "action",
}


class Hub:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.mqtt: mqtt.Client | None = None

    # --- MQTT side (runs in paho's thread) ---
    def start(self) -> None:
        self.loop = asyncio.get_running_loop()
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mts-api-realtime")
        client.on_connect = self._on_connect
        client.on_message = self._on_message
        client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)
        client.loop_start()
        self.mqtt = client

    def stop(self) -> None:
        if self.mqtt:
            self.mqtt.disconnect()
            self.mqtt.loop_stop()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            client.subscribe("secsys/internal/#", qos=1)
            client.subscribe("secsys/actions/+/result", qos=1)
            log.info("Realtime hub listening on MQTT")

    def _on_message(self, client, userdata, msg):
        msg_type = TOPIC_TYPES.get(msg.topic, "action" if msg.topic.startswith("secsys/actions/") else None)
        if msg_type is None:
            return
        try:
            data = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        text = json.dumps({"type": msg_type, "data": data}, ensure_ascii=False)
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.broadcast(text), self.loop)

    # --- WebSocket side (runs in the event loop) ---
    async def broadcast(self, text: str) -> None:
        for ws in list(self.clients):
            try:
                await ws.send_text(text)
            except Exception:
                self.clients.discard(ws)


hub = Hub()
