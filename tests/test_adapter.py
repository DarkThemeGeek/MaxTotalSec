"""Tiny test for ai/adapter.py (no trained model needed).

Run from the project root:
    .venv/bin/python -m tests.test_adapter
"""

from ai.adapter import normalize

BACKEND_BADGE = {
    "id": "5f1c2a9e", "timestamp": "2026-12-05T02:00:00Z", "source_layer": "physical",
    "source_id": "reader_02", "entity": {"type": "user", "id": "u-andrei"}, "event_type": "badge_in",
    "severity": 0, "details": {"method": "ble", "success": True, "reader_id": "reader_02",
                               "zone_id": "server_room", "city": "Cluj-Napoca", "country": "RO",
                               "lat": 46.7712, "lon": 23.6236, "signature_valid": True}}

BACKEND_VPN = {
    "id": "9b2e4f10", "timestamp": "2026-12-05T02:05:00Z", "source_layer": "digital",
    "source_id": "vpn_gateway", "entity": {"type": "user", "id": "u-andrei"}, "event_type": "vpn_login",
    "severity": 0, "details": {"success": False, "ip": "200.147.67.142", "city": "São Paulo",
                               "country": "BR", "lat": -23.5505, "lon": -46.6333,
                               "device_id": "laptop-unknown-7f"}}


def test_backend_format():
    b = normalize(BACKEND_BADGE)
    assert b["event_type"] == "badge_swipe"
    assert b["details"]["zone"] == "server_room"
    assert b["details"]["result"] == "granted"
    # Extra fields are kept.
    for key in ["country", "city", "lat", "lon", "signature_valid", "method"]:
        assert key in b["details"]

    v = normalize(BACKEND_VPN)
    assert v["event_type"] == "login"
    assert v["details"]["device"] == "laptop-unknown-7f"
    assert v["details"]["result"] == "denied"          # success: false
    assert v["details"]["ip"] == "200.147.67.142"

    # The original event is NOT modified.
    assert BACKEND_BADGE["event_type"] == "badge_in" and "zone" not in BACKEND_BADGE["details"]


def test_upload_size_renamed():
    # An upload's size must not look like a download size to the AI.
    up = normalize({"timestamp": "2026-11-24T08:12:00Z", "event_type": "file_upload",
                    "details": {"domain": "claude.ai", "size_mb": 40}})
    assert up["details"]["upload_mb"] == 40 and "size_mb" not in up["details"]


def test_old_format_unchanged():
    old = {"timestamp": "2026-11-24T10:00:00Z", "entity": {"type": "user", "id": "u-elena"},
           "event_type": "file_download", "details": {"size_mb": 30, "device": "laptop-u-elena"}}
    assert normalize(old) == old
    # Normalizing twice gives the same result.
    assert normalize(normalize(BACKEND_VPN)) == normalize(BACKEND_VPN)


if __name__ == "__main__":
    test_backend_format()
    test_upload_size_renamed()
    test_old_format_unchanged()
    print("test_backend_format + test_upload_size_renamed + test_old_format_unchanged passed")
