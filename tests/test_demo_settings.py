"""Tiny test for the MTS_IGNORE_WEEKEND demo setting (both modes).

Run from the project root (needs data/events.json -> `python3 ai/synthetic.py` first):
    .venv/bin/python -m tests.test_demo_settings
"""

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from ai import rules
from ai.explain import explain
from ai.features import build_baselines, extract_features
from ai.model import score_many, train

# Keep the test's location memory away from the real models/last_locations.json.
rules.LOCATIONS_PATH = Path(tempfile.mkdtemp()) / "last_locations.json"
rules.reload_travel_memory()

# Alice never works weekends. Sunday 29 Nov, 13:00 Romania time (11:00 UTC), normal download.
ALICE_SUNDAY = {"timestamp": "2026-11-29T11:00:00Z", "entity": {"type": "user", "id": "u-alice"},
                "event_type": "file_download", "details": {"size_mb": 20, "device": "laptop-u-alice"}}


@contextmanager
def ignore_weekend(value):
    """Temporarily set (or remove) MTS_IGNORE_WEEKEND, then restore the old value."""
    old = os.environ.get("MTS_IGNORE_WEEKEND")
    if value is None:
        os.environ.pop("MTS_IGNORE_WEEKEND", None)
    else:
        os.environ["MTS_IGNORE_WEEKEND"] = value
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("MTS_IGNORE_WEEKEND", None)
        else:
            os.environ["MTS_IGNORE_WEEKEND"] = old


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


if __name__ == "__main__":
    test_features_both_modes()
    test_scoring_both_modes()
    print("test_features_both_modes + test_scoring_both_modes passed")
