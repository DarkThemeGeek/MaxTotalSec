"""Tiny test for ai/model.py.

Run from the project root (needs data/events.json -> `python3 ai/synthetic.py` first):
    .venv/bin/python -m tests.test_model
"""

import json

from ai.model import score_event, train

with open("data/events.json") as fh:
    EVENTS = json.load(fh)


def test_scores():
    train([], EVENTS)

    # Scores of normal events must be in the 0-100 range.
    normal = [score_event(e) for e in EVENTS]
    assert all(0 <= s <= 100 for s in normal)

    # A clearly strange event must score higher than a typical normal one.
    weird = {"timestamp": "2026-11-29T03:00:00Z", "event_type": "file_download",
             "details": {"size_mb": 2000}}
    assert score_event(weird) > sorted(normal)[len(normal) // 2]


if __name__ == "__main__":
    train([], EVENTS)

    print("Scores of 10 normal events:")
    for e in EVENTS[:10]:
        mb = e["details"].get("size_mb", "")
        print(f"  {e['timestamp']}  {e['entity']['id']:7} {e['event_type']:14} {mb!s:6} -> {score_event(e)}")

    weird = {"timestamp": "2026-11-29T03:00:00Z", "event_type": "file_download",
             "details": {"size_mb": 2000}}
    print(f"\nFor comparison, a 2000 MB download at 03:00 on Sunday -> {score_event(weird)}")

    all_scores = [score_event(e) for e in EVENTS]
    print(f"Normal events above alert threshold 70: {sum(s >= 70 for s in all_scores)} of {len(all_scores)}")

    test_scores()
    print("test_scores passed")
