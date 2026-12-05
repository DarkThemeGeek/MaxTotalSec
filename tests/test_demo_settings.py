"""Tiny test for the MTS_IGNORE_WEEKEND demo setting (both modes).

Run from the project root (needs data/events.json -> `python3 ai/synthetic.py` first):
    .venv/bin/python -m tests.test_demo_settings
"""

import json
import os
import tempfile
from contextlib import contextmanager

from ai import rules
from ai.explain import explain
from ai.features import build_baselines, extract_features
from ai.model import score_many, train

# Keep the test's memories (locations, big downloads) away from the real models/ folder.
rules.use_memory_dir(tempfile.mkdtemp())

# Alice never works weekends. Sunday 29 Nov, 13:00 Romania time (11:00 UTC), normal download.
ALICE_SUNDAY = {"timestamp": "2026-11-29T11:00:00Z", "entity": {"type": "user", "id": "u-alice"},
                "event_type": "file_download", "details": {"size_mb": 20, "device": "laptop-u-alice"}}


@contextmanager
def setting(name, value):
    """Temporarily set (or remove) an environment setting, then restore the old value."""
    old = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    try:
        yield
    finally:
        if old is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = old


def ignore_weekend(value):
    return setting("MTS_IGNORE_WEEKEND", value)


def test_features_both_modes():
    # Tiny history: a user who only worked weekdays (Mon + Tue).
    history = [{"timestamp": f"2026-11-2{d}T08:00:00Z", "entity": {"id": "ana"}, "details": {}}
               for d in (3, 4)]
    baselines = build_baselines(history)
    sunday = {"timestamp": "2026-11-29T08:00:00Z", "entity": {"id": "ana"}, "details": {}}

    with ignore_weekend(None):                       # default: OFF
        f = extract_features(sunday, baselines)
        assert f["is_weekend"] == 1 and f["unusual_weekend"] == 1
    with ignore_weekend("1"):                        # ON
        f = extract_features(sunday, baselines)
        assert f["is_weekend"] == 0 and f["unusual_weekend"] == 0
    with ignore_weekend("0"):                        # any value other than "1" = OFF
        assert extract_features(sunday, baselines)["unusual_weekend"] == 1


def test_scoring_both_modes():
    with ignore_weekend(None):
        with open("data/events.json") as fh:
            train([], json.load(fh))

        # OFF (default): weekend rule fires -> at least 50, weekend reason shown.
        s = score_many([ALICE_SUNDAY])[0]
        assert s["final"] >= 50 and s["rule"] == 50
        assert any("weekend" in r for r in explain(ALICE_SUNDAY))

    with ignore_weekend("1"):
        # ON: treated as a weekday -> no weekend rule, no weekend reason, low score.
        s = score_many([ALICE_SUNDAY])[0]
        assert s["rule"] == 0 and not s["rules_fired"]
        assert s["final"] < 30
        assert not any("weekend" in r for r in explain(ALICE_SUNDAY))


def andrei_badge(ts):
    return {"timestamp": ts, "entity": {"type": "user", "id": "u-andrei"}, "event_type": "badge_swipe",
            "details": {"zone": "server_room", "result": "granted", "country": "RO"}}


def test_ignore_hours():
    """MTS_IGNORE_HOURS=1: a LIVE event (now) is not judged on its hour; a scenario event with an
    old night timestamp still is. Pretend the pitch is Monday 7 Dec, 20:00 Romania (18:00 UTC)."""
    from datetime import datetime, timezone
    import ai.features as features

    live = andrei_badge("2026-12-07T18:00:00Z")      # 20:00 Romania, "right now"
    night = andrei_badge("2026-12-07T02:00:00Z")     # 04:00 Romania, scenario timestamp (16 h ago)
    real_now = features._now
    features._now = lambda: datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)
    try:
        with setting("MTS_IGNORE_HOURS", None):      # default: OFF -> evening tap looks unusual
            off = score_many([live])[0]
            assert any("unusual hour" in r for r in explain(live))
        with setting("MTS_IGNORE_HOURS", "1"):       # ON
            on = score_many([live])[0]
            assert extract_features(live, {"_all": {"usual_hours": [9], "works_weekends": False,
                                                    "avg_download_mb": 1, "devices": [], "countries": []}}
                                    )["hour_distance"] == 0
            assert not any("unusual hour" in r for r in explain(live))
            assert on["final"] < 30 < off["final"]
            # The scenario's night event is NOT live -> still unusual hour, still raised.
            assert any("unusual hour" in r for r in explain(night))
            assert score_many([night])[0]["final"] >= 50
    finally:
        features._now = real_now


if __name__ == "__main__":
    test_features_both_modes()
    test_scoring_both_modes()
    test_ignore_hours()
    print("test_features_both_modes + test_scoring_both_modes + test_ignore_hours passed")
