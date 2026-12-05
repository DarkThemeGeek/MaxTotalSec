"""Behavioral AI model: train an Isolation Forest and score events 0-100.

Public functions (contract with the backend, see CLAUDE.md):
    train(entities, events) -> None
    score_event(event) -> float
"""

from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

from ai.features import extract_features

MODEL_PATH = Path("models/isolation_forest.joblib")

# Feature order matters: the model sees a plain list of numbers,
# so training and scoring must always use the same order.
FEATURE_NAMES = ["hour_of_day", "is_off_hours", "is_weekend", "download_mb"]

# Cached in memory after the first load, so score_event() stays fast.
_bundle = None


def _to_vector(event: dict) -> list[float]:
    """Event -> list of numbers in FEATURE_NAMES order."""
    f = extract_features(event)
    return [f[name] for name in FEATURE_NAMES]


def _raw_anomaly(model, X) -> np.ndarray:
    """Isolation Forest's own anomaly score: roughly 0.3-0.5 normal, near 1 = very strange.
    (sklearn returns it negated, so we flip the sign.)"""
    return -model.score_samples(X)


def train(entities: list[dict], events: list[dict]) -> None:
    """Fit the Isolation Forest on (normal) events and save it to disk.
    `entities` is not used yet; it's kept so the backend contract stays the same."""
    global _bundle
    X = np.array([_to_vector(e) for e in events])

    # 100 random trees; random_state makes results repeatable.
    model = IsolationForest(n_estimators=100, random_state=42)
    model.fit(X)

    # Calibration for the 0-100 scale:
    #   "low"  = 95th percentile of training scores -> 95% of normal events score 0-30
    #   "high" = 0.80; Isolation Forest scores rarely go above this in practice -> 100
    raw = _raw_anomaly(model, X)
    _bundle = {"model": model, "low": float(np.percentile(raw, 95)), "high": 0.80,
               "stats": _normal_stats(events)}  # used by explain.py

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(_bundle, MODEL_PATH)


def _normal_stats(events: list[dict]) -> dict:
    """Simple summary of what 'normal' looks like in the training data."""
    feats = [extract_features(e) for e in events]
    hour_counts = {}
    for f in feats:
        hour_counts[f["hour_of_day"]] = hour_counts.get(f["hour_of_day"], 0) + 1
    return {
        "n_events": len(feats),
        "hour_counts": hour_counts,                              # e.g. {9: 30, 10: 12, ...}
        "weekend_share": sum(f["is_weekend"] for f in feats) / len(feats),
        "download_sizes": [f["download_mb"] for f in feats if f["download_mb"] > 0],
    }


def get_bundle() -> dict:
    """Load the saved model + stats once, then reuse them from memory."""
    global _bundle
    if _bundle is None:
        _bundle = joblib.load(MODEL_PATH)
    return _bundle


def score_event(event: dict) -> float:
    """Return a risk score from 0 (normal) to 100 (very anomalous)."""
    bundle = get_bundle()
    raw = _raw_anomaly(bundle["model"], [_to_vector(event)])[0]

    # Typical events get 0-30; rarer ones climb from 30 toward 100.
    low, high = bundle["low"], bundle["high"]
    if raw <= low:
        risk = 30 * raw / low
    else:
        risk = 30 + 70 * (raw - low) / (high - low)
    return round(float(np.clip(risk, 0, 100)), 1)


def main():
    """Demo: train on data/events.json, then score + explain 10 normal events and one attack."""
    import json

    # Imported here (not at the top) because explain.py itself imports model.py.
    from ai.explain import explain

    with open("data/events.json") as fh:
        events = json.load(fh)
    train([], events)

    print("Scores of 10 normal events:")
    for e in events[:10]:
        print(f"  {e['timestamp']}  {e['entity']['id']:7} {e['event_type']:14} "
              f"-> {score_event(e):5}  | {'; '.join(explain(e))}")

    # Hand-made attack: a 2000 MB download at 03:00 on a Sunday.
    attack = {"timestamp": "2026-11-29T03:00:00Z", "event_type": "file_download",
              "details": {"size_mb": 2000}}
    print(f"\nAttack (2000 MB download, Sunday 03:00) -> {score_event(attack)}")
    for reason in explain(attack):
        print(f"  - {reason}")


# Only runs when executed directly, NOT when the backend imports this file.
if __name__ == "__main__":
    main()
