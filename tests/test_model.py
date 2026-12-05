"""Tiny test for ai/model.py.

Run from the project root (needs data/events.json -> `python3 ai/synthetic.py` first):
    .venv/bin/python -m tests.test_model
"""

import json
import tempfile
from pathlib import Path

from ai import rules
from ai.model import get_bundle, score_event, score_many, train

# Keep the test's location memory away from the real models/last_locations.json.
rules.LOCATIONS_PATH = Path(tempfile.mkdtemp()) / "last_locations.json"
rules.reload_travel_memory()

with open("data/events.json") as fh:
    EVENTS = json.load(fh)


def _elena(ts, event_type, details):
    return {"timestamp": ts, "entity": {"type": "user", "id": "u-elena"},
            "event_type": event_type, "details": {"device": "laptop-u-elena", **details}}


def test_scores():
    train([], EVENTS)

    # Normal events: all in 0-100, mostly low, very few false alarms.
    finals = sorted(s["final"] for s in score_many(EVENTS))
    assert all(0 <= s <= 100 for s in finals)
    assert finals[len(finals) // 2] < 30                        # median
    assert sum(s >= 70 for s in finals) / len(finals) < 0.02    # under 2% false alarms

    avg = get_bundle()["baselines"]["u-elena"]["avg_download_mb"]
    # Elena's slightly big download (1.9x her average) -> low.
    assert score_event(_elena("2026-11-24T12:41:00Z", "file_download", {"size_mb": 1.9 * avg})) < 50
    # 800 MB during work hours -> high (rule: >= 5x average).
    assert score_event(_elena("2026-11-24T10:00:00Z", "file_download", {"size_mb": 800})) >= 80
    # Login from a new country -> at least 70.
    assert score_event(_elena("2026-11-24T09:00:00Z", "login", {"country": "RU"})) >= 70
    # Honeytoken -> 100.
    assert score_event(_elena("2026-11-24T11:00:00Z", "honeytoken_access", {"honeytoken": True})) == 100
    # Normal-size download at 03:00 Romania time (01:00 UTC) on a weekday -> clearly raised.
    assert score_event(_elena("2026-11-24T01:00:00Z", "file_download", {"size_mb": avg})) >= 50

    # Personal weekends: Alice (u-alice) never works weekends, Kira (u-kira) often does.
    def sunday(user, mb):
        return {"timestamp": "2026-11-29T11:00:00Z", "entity": {"type": "user", "id": user},
                "event_type": "file_download", "details": {"size_mb": mb, "device": f"laptop-{user}"}}
    # Alice's Sunday -> at least 50 (amber) thanks to the unusual-weekend rule.
    # Kira's Sunday is normal for her -> stays low.
    assert score_event(sunday("u-alice", 20)) >= 50
    assert score_event(sunday("u-kira", 60)) < 30


if __name__ == "__main__":
    test_scores()
    print("test_scores passed")
