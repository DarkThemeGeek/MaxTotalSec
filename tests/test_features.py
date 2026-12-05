"""Tiny test for ai/features.py.

Run from the project root:
    .venv/bin/python -m tests.test_features
"""

import json

from ai.features import build_baselines, extract_features


def test_known_event():
    # Times are judged in ROMANIA time (UTC+2 in winter).
    # Saturday 28 Nov 23:30 UTC = Sunday 29 Nov 01:30 in Romania.
    event = {"timestamp": "2026-11-28T23:30:00Z", "event_type": "file_download",
             "details": {"size_mb": 12.5}}
    f = extract_features(event)
    assert f == {"hour_of_day": 1, "is_off_hours": 1, "is_weekend": 1, "download_mb": 12.5}

    # A login (no size_mb) on Monday 07:00 UTC = 09:00 Romania -> normal hours, weekday, 0 MB.
    event = {"timestamp": "2026-11-23T07:00:00Z", "event_type": "login", "details": {}}
    f = extract_features(event)
    assert f == {"hour_of_day": 9, "is_off_hours": 0, "is_weekend": 0, "download_mb": 0.0}

    # Friday 17:00 UTC is still Friday in Romania (19:00) -> off-hours but not weekend.
    f = extract_features({"timestamp": "2026-11-27T17:00:00Z", "details": {}})
    assert f["hour_of_day"] == 19 and f["is_off_hours"] == 1 and f["is_weekend"] == 0


def test_personal_features():
    # Tiny history for "ana" over two weekdays (Mon + Tue): active 09:00-10:00 Romania time
    # (07:00-08:00 UTC), downloads average 10 MB, one laptop, Romania. Plus ONE late login at 20:00.
    history = []
    for day in ["2026-11-23", "2026-11-24"]:
        history += [
            {"timestamp": f"{day}T07:00:00Z", "entity": {"id": "ana"}, "event_type": "login",
             "details": {"device": "laptop-ana", "country": "RO"}},
            {"timestamp": f"{day}T08:00:00Z", "entity": {"id": "ana"}, "event_type": "file_download",
             "details": {"size_mb": 10, "device": "laptop-ana"}},
        ]
    history.append({"timestamp": "2026-11-24T18:00:00Z", "entity": {"id": "ana"}, "event_type": "login",
                    "details": {"device": "laptop-ana", "country": "RO"}})
    baselines = build_baselines(history)
    assert baselines["ana"]["usual_hours"] == [9, 10]       # 20:00 happened on only 1 day -> not a habit
    assert baselines["ana"]["works_weekends"] is False
    assert baselines["ana"]["avg_download_mb"] == 10

    # 100 MB at 14:00 Romania time (12:00 UTC) from a new phone in France.
    event = {"timestamp": "2026-11-24T12:00:00Z", "entity": {"id": "ana"}, "event_type": "file_download",
             "details": {"size_mb": 100, "device": "phone-x", "country": "FR"}}
    f = extract_features(event, baselines)
    assert f["download_ratio"] == 10       # 100 MB / 10 MB average
    assert f["hour_distance"] == 4         # 14:00 is 4h after her latest usual hour (10:00)
    assert f["new_device"] == 1
    assert f["new_country"] == 1
    assert f["unusual_weekend"] == 0       # Tuesday

    # Same download on a Sunday -> unusual weekend for ana.
    f = extract_features({**event, "timestamp": "2026-11-29T10:00:00Z"}, baselines)
    assert f["unusual_weekend"] == 1


def print_first_three():
    # Needs data/events.json -> run `python3 ai/synthetic.py` first.
    with open("data/events.json") as fh:
        events = json.load(fh)
    baselines = build_baselines(events)
    for e in events[:3]:
        print(e["timestamp"], e["event_type"], "->", extract_features(e, baselines))


if __name__ == "__main__":
    test_known_event()
    test_personal_features()
    print("test_known_event + test_personal_features passed\n")
    print_first_three()
