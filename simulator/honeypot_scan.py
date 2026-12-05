"""Demo scenario 3: an outside attacker probes our decoys (honeypot) and steals a planted key.

185.220.101.7 scans the decoy SSH, tries default passwords, gets "in", runs `cat .env`,
then tries to use the fake AWS key it found there (honeytoken) -> incident -> block_ip proposed.

Run:  docker compose run --rm worker python -m simulator.honeypot_scan

The event format below is OUR assumption for the honeypot (teammate A). If A publishes
different event_type / source_id names, change them here and tell the AI teammate.
"""

import argparse
import uuid
from datetime import datetime, timezone

from simulator.publish import publish_all

ATTACKER = "185.220.101.7"


def _hit(ts: str, service: str, event_type: str, details: dict) -> tuple[str, dict]:
    return (f"secsys/honeypot/{service}", {
        "id": str(uuid.uuid4()), "timestamp": ts, "source_layer": "digital",
        "source_id": f"honeypot_{service}", "entity": {"type": "device", "id": ATTACKER},
        "event_type": event_type, "severity": 0,
        "details": {"ip": ATTACKER, "country": "DE", "service": service, **details}})


def build(date: str, hour: str = "14") -> list[tuple[str, dict]]:
    t = lambda minute: f"{date}T{hour}:{minute}:00Z"
    return _build(t)


def build_from(start: datetime) -> list[tuple[str, dict]]:
    """Same attack, starting at `start` (used by the console's "Run scenario" button)."""
    from datetime import timedelta
    t = lambda minute: (start + timedelta(minutes=int(minute))).strftime("%Y-%m-%dT%H:%M:%SZ")
    return _build(t)


def _build(t) -> list[tuple[str, dict]]:
    return [
        _hit(t("00"), "ssh", "honeypot_connect", {"port": 22}),
        _hit(t("01"), "ssh", "honeypot_auth_attempt", {"port": 22, "username": "root", "success": False}),
        _hit(t("02"), "ssh", "honeypot_auth_attempt", {"port": 22, "username": "admin", "success": True}),
        _hit(t("03"), "ssh", "honeypot_command", {"port": 22, "command": "cat /srv/app/.env"}),
        _hit(t("05"), "http", "honeypot_connect", {"port": 8080, "path": "/admin"}),
        # The attacker tries the fake AWS key it found in the decoy .env file
        ("secsys/honeytoken/ht-aws-key", {
            "id": str(uuid.uuid4()), "timestamp": t("07"), "source_layer": "digital",
            "source_id": "honeytoken_monitor", "entity": {"type": "device", "id": ATTACKER},
            "event_type": "honeytoken_access", "severity": 0,
            "details": {"ip": ATTACKER, "country": "DE", "file": "AWS_SECRET_ACCESS_KEY (decoy .env)"}}),
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    publish_all(build(parser.parse_args().date), pause=0.5)
