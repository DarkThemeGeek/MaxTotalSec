"""Tiny test for ai/explain.py.

Run from the project root (needs data/events.json -> `python3 ai/synthetic.py` first):
    .venv/bin/python -m tests.test_explain
"""

import json

from ai.explain import explain
from ai.model import train


def _elena_download(timestamp, mb):
    return {"timestamp": timestamp, "entity": {"type": "user", "id": "u-elena"},
            "event_type": "file_download", "details": {"size_mb": mb, "device": "laptop-u-elena"}}


def test_explain():
    with open("data/events.json") as fh:
        train([], json.load(fh))

    # Attack 1: 2000 MB at 03:00 Romania time (01:00 UTC) on Sunday.
    # Elena (u-elena) works weekends, so no weekend reason.
    reasons = explain(_elena_download("2026-11-29T01:00:00Z", 2000))
    print("attack 1:", reasons)
    assert len(reasons) == 2
    assert any("above Elena's average" in r for r in reasons)
    assert any("unusual hour for Elena (03:00)" in r for r in reasons)

    # Alice (u-alice) never works weekends -> Sunday is a reason for her.
    alice = {"timestamp": "2026-11-29T11:00:00Z", "entity": {"type": "user", "id": "u-alice"},
             "event_type": "file_download", "details": {"size_mb": 20, "device": "laptop-u-alice"}}
    reasons = explain(alice)
    print("alice sunday:", reasons)
    assert reasons == ["weekend (Sunday), Alice doesn't usually work weekends"]

    # Attack 2: 800 MB during work hours -> only the download is unusual.
    reasons = explain(_elena_download("2026-11-24T10:00:00Z", 800))
    print("attack 2:", reasons)
    assert len(reasons) == 1 and "800 MB" in reasons[0] and "Elena's average" in reasons[0]

    # Many signals at once: rules first (highest score first), then the anomaly reason, max 4.
    # Tuesday 03:00 Romania time, 800 MB, from a new phone in Russia.
    many = {"timestamp": "2026-11-24T01:00:00Z", "entity": {"type": "user", "id": "u-elena"},
            "event_type": "file_download",
            "details": {"size_mb": 800, "device": "phone-x", "country": "RU"}}
    reasons = explain(many)
    print("many:    ", reasons)
    assert len(reasons) == 4
    assert reasons[0].startswith("download 800 MB")          # rule 80
    assert reasons[1].startswith("new country for Elena")    # rule 70
    assert reasons[2].startswith("new device for Elena")     # rule 60
    assert reasons[3].startswith("unusual hour for Elena")   # anomaly reason, after the rules

    # Normal: 20 MB on a Tuesday at 10:00 -> nothing unusual.
    reasons = explain(_elena_download("2026-11-24T10:00:00Z", 20))
    print("normal:  ", reasons)
    assert reasons == ["no unusual features, looks like normal activity"]


if __name__ == "__main__":
    test_explain()
    print("test_explain passed")
