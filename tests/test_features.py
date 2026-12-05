"""Tiny test for ai/features.py.

Run from the project root:
    python3 -m tests.test_features
"""

import json

from ai.features import extract_features


def test_known_event():
    # A hand-made download on Saturday 28 Nov 2026 at 23:30 UTC.
    event = {"timestamp": "2026-11-28T23:30:00Z", "event_type": "file_download",
             "details": {"size_mb": 12.5}}
    f = extract_features(event)
    assert f == {"hour_of_day": 23, "is_off_hours": 1, "is_weekend": 1, "download_mb": 12.5}

    # A login (no size_mb) on Monday at 09:00 -> normal hours, weekday, 0 MB.
    event = {"timestamp": "2026-11-23T09:00:00Z", "event_type": "login", "details": {}}
    f = extract_features(event)
    assert f == {"hour_of_day": 9, "is_off_hours": 0, "is_weekend": 0, "download_mb": 0.0}


def print_first_three():
    # Needs data/events.json -> run `python3 ai/synthetic.py` first.
    with open("data/events.json") as fh:
        events = json.load(fh)
    for e in events[:3]:
        print(e["timestamp"], e["event_type"], "->", extract_features(e))


if __name__ == "__main__":
    test_known_event()
    print("test_known_event passed\n")
    print_first_three()
