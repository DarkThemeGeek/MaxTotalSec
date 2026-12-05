import os

HOST = os.getenv("TARGET_HOST", "localhost")
API_BASE = f"http://{HOST}:{os.getenv('API_PORT', '8000')}"
CONSOLE_BASE = f"http://{HOST}:{os.getenv('CONSOLE_PORT', '3000')}"
MOBILE_BASE = f"http://{HOST}:{os.getenv('MOBILE_PORT', '8090')}"
MQTT_HOST = HOST
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
HONEYPOT_SSH_PORT = int(os.getenv("HONEYPOT_SSH_PORT", "2222"))
HONEYPOT_HTTP_PORT = int(os.getenv("HONEYPOT_HTTP_PORT", "8080"))
PG_HOST = HOST
PG_PORT = int(os.getenv("PG_PORT", "5432"))
PG_USER = os.getenv("PG_USER", "mts")
PG_PASSWORD = os.getenv("PG_PASSWORD", "")
PG_DB = os.getenv("PG_DB", "maxtotalsec")
TIMEOUT = 5