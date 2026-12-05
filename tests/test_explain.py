"""Tiny test for ai/explain.py.

Run from the project root (needs data/events.json -> `python3 ai/synthetic.py` first):
    .venv/bin/python -m tests.test_explain
"""

import json

from ai.explain import explain
from ai.model import train


def test_explain():
    with open("data/events.json") as fh:
        train([], json.load(fh))

    # Attack: 2000 MB at 03:00 on Sunday -> all three reasons should appear.
    attack = {"timestamp": "2026-11-29T03:00:00Z", "event_type": "file_download",
              "details": {"size_mb": 2000}}
    reasons = explain(attack)
    print("attack:", reasons)
    assert len(reasons) == 3
    assert any("off-hours (03:00)" in r for r in reasons)
    assert any("weekend (Sunday)" in r for r in reasons)
    assert any("download 2000 MB" in r for r in reasons)

    # Normal: 20 MB download on a Tuesday at 10:00 -> nothing unusual.
    normal = {"timestamp": "2026-11-24T10:00:00Z", "event_type": "file_download",
              "details": {"size_mb": 20}}
    reasons = explain(normal)
    print("normal:", reasons)
    assert reasons == ["no unusual features, looks like normal activity"]


if __name__ == "__main__":
    test_explain()
    print("test_explain passed")
