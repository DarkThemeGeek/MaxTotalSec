"""Minimal honeypot: a fake SSH server (port 2222) and a fake admin page (port 8080).

Nothing here is real and NOTHING the attacker types is ever executed: every answer is
canned text. Each interaction is published to the event bus so the AI can score it:

    topic   secsys/honeypot/{ssh|http}
    event   honeypot_connect | honeypot_auth_attempt | honeypot_command
    entity  {"type": "device", "id": <attacker IP>}
    details ip, service, port, plus username/success, command or path

Run:  docker compose up -d honeypot
Try:  nc localhost 2222          (login admin / admin, then: ls, cat .env, whoami, exit)
      curl http://localhost:8080/admin      curl http://localhost:8080/.env

Response: when a responder approves "block_ip" in the console, the backend publishes
secsys/actions/{id}/result. We listen and refuse that IP from then on (SSH closes at once,
the admin page answers 403); "reversed" unblocks it. Every refused try is published as
honeypot_blocked, so the console shows the block working.
"""

import asyncio
import json
import logging
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
SSH_PORT = int(os.getenv("HONEYPOT_SSH_PORT", "2222"))
HTTP_PORT = int(os.getenv("HONEYPOT_HTTP_PORT", "8080"))

MAX_TEXT = 200          # attacker text is cut to this length before publishing
IDLE_TIMEOUT_S = 120    # close idle SSH sessions
MAX_COMMANDS = 50       # per SSH session

# "Weak" logins that let the attacker into the FAKE shell (to see what they do next).
LURE_LOGINS = {("admin", "admin"), ("root", "root"), ("root", "toor"), ("ubuntu", "ubuntu"), ("admin", "123456")}

# Decoy secrets: fake, never valid anywhere. Same idea as the honeytoken in simulator/honeypot_scan.py.
DECOY_ENV = (
    "DB_HOST=prod-db-01.internal\nDB_USER=app\nDB_PASSWORD=Winter2026!\n"
    "AWS_ACCESS_KEY_ID=AKIAMTSDECOY7EXAMPLE\nAWS_SECRET_ACCESS_KEY=mts/decoy/9fK2pQx7LrT4vWb8ZcY1nHs5EXAMPLE\n"
)
FAKE_FILES = {".env": DECOY_ENV, "deploy.sh": "#!/bin/sh\nrsync -a ./ prod:/srv/app\n",
              "backup.sql": "-- PostgreSQL dump (truncated)\n"}

log = logging.getLogger("honeypot")


# --- Event bus -----------------------------------------------------------------
class Blocklist:
    """IPs a responder approved to block (in memory: a restart clears it)."""

    def __init__(self):
        self._ips: set[str] = set()
        self._lock = threading.Lock()

    def update(self, ip: str, blocked: bool) -> None:
        with self._lock:
            (self._ips.add if blocked else self._ips.discard)(ip)
        log.warning("%s %s at the honeypot firewall", "BLOCKED" if blocked else "Unblocked", ip)

    def __contains__(self, ip: str) -> bool:
        with self._lock:
            return ip in self._ips


blocklist = Blocklist()


class Bus:
    """Thread-safe MQTT publisher (the SSH and HTTP parts both use it).
    It also listens for approved block_ip actions."""

    def __init__(self):
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"mts-honeypot-{os.getpid()}")
        self.client.reconnect_delay_set(1, 10)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_action

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            client.subscribe("secsys/actions/+/result", qos=1)   # again after every reconnect

    def _on_action(self, client, userdata, msg):
        try:
            action = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if action.get("type") != "block_ip" or not action.get("target"):
            return
        if action.get("status") == "executed":
            blocklist.update(str(action["target"]), True)
        elif action.get("status") == "reversed":
            blocklist.update(str(action["target"]), False)

    def start(self):
        while True:  # the broker may start after us
            try:
                self.client.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
                break
            except OSError as exc:
                log.warning("MQTT not ready (%s), retrying...", exc)
                time.sleep(2)
        self.client.loop_start()
        log.info("Connected to MQTT %s:%s", MQTT_HOST, MQTT_PORT)

    def publish(self, service: str, port: int, ip: str, event_type: str, **details):
        event = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source_layer": "digital",
            "source_id": f"honeypot_{service}",
            "entity": {"type": "device", "id": ip},
            "event_type": event_type,
            "severity": 0,
            "details": {"ip": ip, "service": service, "port": port, **details},
        }
        self.client.publish(f"secsys/honeypot/{service}", json.dumps(event, ensure_ascii=False), qos=1)
        log.info("%s %s %s %s", service, ip, event_type, details)


bus = Bus()


def clean(text: str) -> str:
    """Attacker text -> one short printable line (it is DATA, never executed)."""
    text = "".join(ch if ch.isprintable() else " " for ch in text)
    return " ".join(text.split())[:MAX_TEXT]


# --- Fake SSH ----------------------------------------------------------------------
def fake_shell_answer(command: str, user: str) -> str:
    """Canned output for a few common commands. Nothing is executed."""
    parts = command.split()
    if not parts:
        return ""
    name = parts[0]
    if name == "ls":
        return "  ".join(sorted(FAKE_FILES)) + "\n"
    if name == "whoami":
        return user + "\n"
    if name == "id":
        return f"uid=1000({user}) gid=1000({user}) groups=1000({user}),27(sudo)\n"
    if name == "uname":
        return "Linux prod-db-01 5.15.0-91-generic #101-Ubuntu SMP x86_64 GNU/Linux\n"
    if name == "pwd":
        return f"/home/{user}\n"
    if name == "cat" and len(parts) > 1:
        file = parts[1].split("/")[-1]
        return FAKE_FILES.get(file, f"cat: {parts[1]}: No such file or directory\n")
    return f"{name}: command not found\n"


async def handle_ssh(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    ip = writer.get_extra_info("peername")[0]
    if ip in blocklist:
        bus.publish("ssh", SSH_PORT, ip, "honeypot_blocked", action="connection refused")
        writer.close()
        return
    bus.publish("ssh", SSH_PORT, ip, "honeypot_connect")

    async def readline(timeout=IDLE_TIMEOUT_S) -> str | None:
        try:
            line = await asyncio.wait_for(reader.readline(), timeout)
        except asyncio.TimeoutError:
            return None
        return line.decode("utf-8", errors="replace").strip() if line else None

    try:
        writer.write(b"SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.6\r\n")
        await writer.drain()
        first = await readline(timeout=2)
        if first and first.startswith("SSH-"):
            return  # a real SSH client: the connect is logged, we don't speak the full protocol

        user = ""
        for _ in range(3):  # 3 login tries, like a real server
            if first:
                user, first = first, None  # they typed the username right away
            else:
                writer.write(b"login: ")
                await writer.drain()
                user = await readline()
                if user is None:
                    return
            writer.write(b"Password: ")
            await writer.drain()
            password = await readline()
            if password is None:
                return
            ok = (user, password) in LURE_LOGINS
            bus.publish("ssh", SSH_PORT, ip, "honeypot_auth_attempt", username=clean(user), success=ok)
            if ok:
                break
            writer.write(b"Login incorrect\r\n")
        else:
            return

        writer.write(b"Welcome to Ubuntu 22.04.3 LTS (GNU/Linux 5.15.0-91-generic x86_64)\r\n\r\n")
        for _ in range(MAX_COMMANDS):
            writer.write(f"{clean(user)}@prod-db-01:~$ ".encode())
            await writer.drain()
            command = await readline()
            if command is None or command in ("exit", "logout"):
                break
            if not command:
                continue
            bus.publish("ssh", SSH_PORT, ip, "honeypot_command", command=clean(command))
            writer.write(fake_shell_answer(command, clean(user)).replace("\n", "\r\n").encode())
    except (ConnectionError, OSError):
        pass
    finally:
        writer.close()


# --- Fake admin page -----------------------------------------------------------
LOGIN_PAGE = b"""<!doctype html><html><head><title>Admin - prod</title></head><body style="font-family:sans-serif">
<h2>Administration</h2><form method="post" action="/admin/login">
<input name="username" placeholder="Username"><br><input name="password" type="password" placeholder="Password"><br>
<button>Sign in</button></form></body></html>"""


class AdminHandler(BaseHTTPRequestHandler):
    server_version = "nginx/1.18.0"   # look like a normal web server
    sys_version = ""

    def _ip(self) -> str:
        return self.client_address[0]

    def _send(self, status: int, body: bytes, content_type="text/html; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _refuse_if_blocked(self) -> bool:
        if self._ip() in blocklist:
            bus.publish("http", HTTP_PORT, self._ip(), "honeypot_blocked",
                        action="request refused", path=clean(self.path))
            self._send(403, b"<h1>403 Forbidden</h1>")
            return True
        return False

    def do_GET(self):
        if self._refuse_if_blocked():
            return
        path = clean(self.path)
        bus.publish("http", HTTP_PORT, self._ip(), "honeypot_connect", path=path)
        if self.path.split("?")[0] in ("/.env", "/admin/.env"):
            self._send(200, DECOY_ENV.encode(), "text/plain")
        elif self.path.startswith("/admin") or self.path == "/":
            self._send(200, LOGIN_PAGE)
        else:
            self._send(404, b"<h1>404 Not Found</h1>")

    def do_POST(self):
        if self._refuse_if_blocked():
            return
        length = min(int(self.headers.get("Content-Length") or 0), 4096)
        form = parse_qs(self.rfile.read(length).decode("utf-8", errors="replace"))
        user = clean((form.get("username") or [""])[0])
        bus.publish("http", HTTP_PORT, self._ip(), "honeypot_auth_attempt",
                    username=user, success=False, path=clean(self.path))
        self._send(401, LOGIN_PAGE.replace(b"<h2>Administration</h2>",
                                           b"<h2>Administration</h2><p style='color:red'>Invalid credentials</p>"))

    def log_message(self, *args):  # quiet: we log our own events
        pass


def run_http():
    ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), AdminHandler).serve_forever()


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    bus.start()
    threading.Thread(target=run_http, daemon=True).start()
    server = await asyncio.start_server(handle_ssh, "0.0.0.0", SSH_PORT)
    log.info("Fake SSH on :%s, fake admin page on :%s", SSH_PORT, HTTP_PORT)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
