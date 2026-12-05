"""Demo scenario 2: credential theft / impossible travel.

Andrei badges into the Cluj server room at 02:00 UTC (04:00 Romania time),
then "Andrei" logs in through the VPN from Sao Paulo 5 minutes later, from an unknown laptop.

Run (no local Python setup needed):
    docker compose run --rm worker python -m simulator.impossible_travel
Optional: --date 2026-12-03  (default: the most recent weekday, UTC)

Why a weekday: the AI flags weekend activity for users who don't work weekends,
and the hackathon is on a weekend. On a weekday the story is clean:
amber badge-in at an unusual hour -> red impossible travel -> one incident, two layers.
"""

import argparse
import uuid
from datetime import datetime, timedelta, timezone

from simulator.publish import publish_all


def build(date: str) -> list[tuple[str, dict]]:
    badge = {
        "id": str(uuid.uuid4()),
        "timestamp": f"{date}T02:00:00Z",
        "source_layer": "physical",
        "source_id": "reader_02",
        "entity": {"type": "user", "id": "u-andrei"},
        "event_type": "badge_in",
        "severity": 0,
        "details": {"method": "ble", "success": True, "reader_id": "reader_02",
                    "zone_id": "server_room", "signature_valid": True},
        # no city/lat/lon on purpose: the backend adds them from the zones table
    }
    vpn = {
        "id": str(uuid.uuid4()),
        "timestamp": f"{date}T02:05:00Z",
        "source_layer": "digital",
        "source_id": "vpn_gateway",
        "entity": {"type": "user", "id": "u-andrei"},
        "event_type": "vpn_login",
        "severity": 0,
        "details": {"success": True, "ip": "200.147.67.142", "city": "São Paulo", "country": "BR",
                    "lat": -23.5505, "lon": -46.6333, "device_id": "laptop-unknown-7f"},
    }
    return [("secsys/physical/server_room/reader_02", badge), ("secsys/digital/vpn_gateway", vpn)]


def last_weekday() -> str:
    day = datetime.now(timezone.utc).date()
    while day.weekday() >= 5:          # Saturday=5, Sunday=6
        day -= timedelta(days=1)
    return day.isoformat()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=last_weekday())
    args = parser.parse_args()
    publish_all(build(args.date))
