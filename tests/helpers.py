import socket
import time
import json
import uuid
import requests
import paho.mqtt.client as mqtt
from config import *

RESULTS = []

def record(name, passed, detail=""):
    RESULTS.append((name, passed, detail))
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name} {detail}")

def port_open(host, port, timeout=2):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

def mqtt_publish(topic, payload, qos=1):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=10)
    client.loop_start()
    info = client.publish(topic, payload if isinstance(payload, (str, bytes)) else json.dumps(payload), qos=qos)
    info.wait_for_publish(timeout=TIMEOUT)
    client.loop_stop()
    client.disconnect()
    return info.rc == 0

def new_id():
    return str(uuid.uuid4())