"""Demo scenario 1: insider data leak + shadow AI + honeytoken.

Elena (finance) badges into the empty office late at night (physical), logs in,
downloads 800 MB (far above her average),
uploads it to chatgpt.com 12 minutes later (shadow AI), then opens a bait file
(honeytoken) on the decoy share. Each step raises the same incident.

Run:  docker compose run --rm worker python -m simulator.insider
Optional: --date 2026-12-03  (default: the most recent weekday, UTC)
"""

import argparse
import uuid

from simulator.impossible_travel import last_weekday
from simulator.publish import publish_all


def _event(ts: str, layer: str, source: str, event_type: str, details: dict) -> dict:
    return {"id": str(uuid.uuid4()), "timestamp": ts, "source_layer": layer, "source_id": source,
            "entity": {"type": "user", "id": "u-elena"}, "event_type": event_type, "severity": 0,
            "details": details}


def build(date: str) -> list[tuple[str, dict]]:
    laptop = "laptop-u-elena"
    # 21:27 UTC: within the 15-min correlation window of the 21:40 download, so it joins the incident.
    badge = {"id": str(uuid.uuid4()), "timestamp": f"{date}T21:27:00Z", "source_layer": "physical",
             "source_id": "reader_03", "entity": {"type": "user", "id": "u-elena"}, "event_type": "badge_in",
             "severity": 0, "details": {"method": "ble", "success": True, "reader_id": "reader_03",
                                        "zone_id": "office_b", "signature_valid": True}}
    return [
        # 23:27 Romania time: Elena badges into the empty office (physical layer)
        ("secsys/physical/office_b/reader_03", badge),
        # 23:30: logs in to the VPN, her usual laptop
        ("secsys/digital/vpn_gateway", _event(f"{date}T21:30:00Z", "digital", "vpn_gateway", "vpn_login", {
            "success": True, "ip": "10.0.0.15", "city": "Cluj-Napoca", "country": "RO",
            "lat": 46.7712, "lon": 23.6236, "device_id": laptop})),
        # 23:40: huge download from the file server
        ("secsys/digital/file_server", _event(f"{date}T21:40:00Z", "digital", "file_server", "file_download", {
            "file": "clients_export_full.zip", "size_mb": 800, "device_id": laptop, "ip": "10.0.0.15"})),
        # 23:52: the same data uploaded to an AI website (shadow AI)
        ("secsys/digital/proxy", _event(f"{date}T21:52:00Z", "digital", "web_proxy", "file_upload", {
            "file": "clients_export_full.zip", "size_mb": 780, "domain": "chatgpt.com",
            "url": "https://chatgpt.com/backend-api/files", "device_id": laptop, "ip": "10.0.0.15"})),
        # 23:55: opens the bait file planted by the honeypot (honeytoken)
        ("secsys/honeytoken/ht-clients-csv", _event(f"{date}T21:55:00Z", "digital", "decoy_share",
                                                     "honeytoken_access", {
            "file": "clients_2026_full.csv", "device_id": laptop, "ip": "10.0.0.15"})),
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=last_weekday())
    publish_all(build(parser.parse_args().date))
