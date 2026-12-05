"""Tiny test for ai/rules.py (no trained model needed).

Run from the project root:
    .venv/bin/python -m tests.test_rules
"""

import json
import tempfile
from pathlib import Path

from ai import rules
from ai.rules import reload_travel_memory, reset_travel_memory, rule_score

# Keep the test's location memory away from the real models/last_locations.json.
rules.LOCATIONS_PATH = Path(tempfile.mkdtemp()) / "last_locations.json"
reload_travel_memory()

NORMAL = {"download_ratio": 1.2, "new_country": 0, "new_device": 0, "unusual_weekend": 0}


def test_rules():
    plain = {"event_type": "file_download", "details": {}}
    assert rule_score(plain, NORMAL) == (0, [])                                    # nothing fires
    assert rule_score(plain, {**NORMAL, "download_ratio": 5})[0] == 80             # 5x average
    assert rule_score(plain, {**NORMAL, "new_country": 1})[0] == 70
    assert rule_score(plain, {**NORMAL, "new_device": 1})[0] == 60
    assert rule_score(plain, {**NORMAL, "unusual_weekend": 1})[0] == 50            # amber

    honey = {"event_type": "honeytoken_access", "details": {"honeytoken": True}}
    assert rule_score(honey, NORMAL)[0] == 100

    # Several rules at once -> the highest wins, all are listed (highest first).
    score, fired = rule_score(plain, {**NORMAL, "new_device": 1, "new_country": 1})
    assert score == 70 and fired == ["new country", "new device"]


def test_badge_signature():
    bad = {"event_type": "badge_swipe", "details": {"signature_valid": False}}
    good = {"event_type": "badge_swipe", "details": {"signature_valid": True}}
    missing = {"event_type": "badge_swipe", "details": {}}
    assert rule_score(bad, NORMAL)[0] == 90
    assert rule_score(good, NORMAL)[0] == 0
    assert rule_score(missing, NORMAL)[0] == 0          # field missing = rule doesn't fire


def _at(ts, lat, lon, city):
    return {"timestamp": ts, "entity": {"id": "u-test"}, "event_type": "login",
            "details": {"lat": lat, "lon": lon, "city": city}}


def test_impossible_travel():
    reset_travel_memory()
    # First event: nothing to compare with.
    assert rule_score(_at("2026-12-05T02:00:00Z", 46.77, 23.62, "Cluj-Napoca"), NORMAL)[0] == 0
    # 5 minutes later in Sao Paulo (~10,500 km) -> impossible.
    score, fired = rule_score(_at("2026-12-05T02:05:00Z", -23.55, -46.63, "São Paulo"), NORMAL)
    assert score == 85 and fired[0].startswith("impossible travel")

    reset_travel_memory()
    # Cluj -> Bucharest (~320 km) in 5 hours = ~64 km/h -> fine.
    rule_score(_at("2026-12-05T08:00:00Z", 46.77, 23.62, "Cluj-Napoca"), NORMAL)
    assert rule_score(_at("2026-12-05T13:00:00Z", 44.43, 26.10, "Bucharest"), NORMAL)[0] == 0
    # Same city a minute later (small jump) -> ignored.
    assert rule_score(_at("2026-12-05T13:01:00Z", 44.44, 26.11, "Bucharest"), NORMAL)[0] == 0


def test_memory_survives_restart():
    reset_travel_memory()
    rule_score(_at("2026-12-05T02:00:00Z", 46.77, 23.62, "Cluj-Napoca"), NORMAL)

    # The location was saved to the file...
    saved = json.loads(rules.LOCATIONS_PATH.read_text())
    assert saved["u-test"]["city"] == "Cluj-Napoca"

    # ...so after a "restart" (in-memory copy dropped) the rule still knows it.
    reload_travel_memory()
    score, _ = rule_score(_at("2026-12-05T02:05:00Z", -23.55, -46.63, "São Paulo"), NORMAL)
    assert score == 85


if __name__ == "__main__":
    test_rules()
    test_badge_signature()
    test_impossible_travel()
    test_memory_survives_restart()
    print("test_rules + test_badge_signature + test_impossible_travel + test_memory_survives_restart passed")
