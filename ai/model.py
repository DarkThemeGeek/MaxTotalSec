"""Behavioral AI model: train an Isolation Forest and score events 0-100.

Public functions (contract with the backend, see CLAUDE.md):
    train(entities, events) -> None
    score_event(event) -> float
    analyze_event(event) -> dict   (scores + reasons, see docs/AI_INPUT.md)

Events may be in the backend format or our internal one: normalize() handles both.
"""

from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

from ai.adapter import normalize
from ai.features import build_baselines, extract_features, is_user_entity
from ai.rules import rule_score

MODEL_PATH = Path("models/isolation_forest.joblib")

# Feature order matters: the model sees a plain list of numbers,
# so training and scoring must always use the same order.
# All are PERSONAL features (compared to the user's own baseline).
FEATURE_NAMES = ["hour_distance", "unusual_weekend", "download_ratio", "new_device", "new_country"]

# Cached in memory after the first load, so score_event() stays fast.
_bundle = None


def _to_vector(event: dict, baselines: dict) -> list[float]:
    """Event -> list of numbers in FEATURE_NAMES order."""
    f = extract_features(event, baselines)
    return [f[name] for name in FEATURE_NAMES]


def _raw_anomaly(model, X) -> np.ndarray:
    """Isolation Forest's own anomaly score: roughly 0.3-0.5 normal, near 1 = very strange.
    (sklearn returns it negated, so we flip the sign.)"""
    return -model.score_samples(X)


# learns normal behavior
def train(entities: list[dict], events: list[dict]) -> None:
    """Learn per-user baselines, fit the Isolation Forest on (normal) events, save both.
    `entities` is not used yet; it's kept so the backend contract stays the same."""
    global _bundle
    events = [normalize(e) for e in events]   # backend format -> internal format
    # The model learns PERSON behaviour, so devices/zones (e.g. honeypot attackers) are left out.
    events = [e for e in events if is_user_entity(e)]

    # 1. Each user's normal habits (usual hours, average MB, devices, countries).
    baselines = build_baselines(events)

    # 2. Turn every event into personal features, then fit the model.
    X = np.array([_to_vector(e, baselines) for e in events])
    model = IsolationForest(n_estimators=100, random_state=42)  # 100 random trees
    model.fit(X)

    # 3. Calibration for the 0-100 scale:
    #   "low"  = 95th percentile of training scores -> 95% of normal events score 0-30
    #   "high" = 0.80; Isolation Forest scores rarely go above this in practice -> 100
    raw = _raw_anomaly(model, X)
    _bundle = {
        "model": model,
        "low": float(np.percentile(raw, 95)),
        "high": 0.80,
        "baselines": baselines,
        "stats": _normal_stats(X),  # used by explain.py
    }

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(_bundle, MODEL_PATH)


def _normal_stats(X: np.ndarray) -> dict:
    """For each feature, the list of values seen in normal training events.
    explain.py uses this to ask 'how many normal events were this unusual?'."""
    return {name: X[:, i].tolist() for i, name in enumerate(FEATURE_NAMES)}


def get_bundle() -> dict:
    """Load the saved model + baselines + stats once, then reuse them from memory."""
    global _bundle
    if _bundle is None:
        _bundle = joblib.load(MODEL_PATH)
    return _bundle


def score_many(events: list[dict]) -> list[dict]:
    """Score several events at once (faster than one by one).
    Returns, per event: {"anomaly": .., "rule": .., "final": .., "rules_fired": [..]}.
    Events must be in time order (the impossible-travel rule remembers locations)."""
    events = [normalize(e) for e in events]   # backend format -> internal format
    bundle = get_bundle()
    feats = [extract_features(e, bundle["baselines"]) for e in events]
    X = [[f[name] for name in FEATURE_NAMES] for f in feats]
    raw = _raw_anomaly(bundle["model"], X)

    # Anomaly score 0-100: typical events get 0-30; rarer ones climb from 30 toward 100.
    low, high = bundle["low"], bundle["high"]
    anomaly = np.where(raw <= low, 30 * raw / low, 30 + 70 * (raw - low) / (high - low))
    anomaly = np.clip(anomaly, 0, 100)

    results = []
    for e, f, a in zip(events, feats, anomaly):
        if not is_user_entity(e):
            a = 0.0   # no personal baseline for devices/zones -> only rules decide
        r, fired = rule_score(e, f)
        results.append({"anomaly": round(float(a), 1), "rule": r,
                        "final": round(max(float(a), r), 1),   # final_risk = max(rule, anomaly)
                        "rules_fired": fired})
    return results


def score_event(event: dict) -> float:
    """Return the final risk score from 0 (normal) to 100 (very risky)."""
    return score_many([normalize(event)])[0]["final"]


def analyze_event(event: dict) -> dict:
    """Score one event and explain it. Returns:
    {event_id, anomaly, rule, final, rules_fired, reasons}  (see docs/AI_INPUT.md)."""
    # Imported here (not at the top) because explain.py itself imports model.py.
    from ai.explain import explain
    from ai.rules import TRAVEL_SCORE

    event = normalize(event)
    s = score_many([event])[0]

    # Impossible travel depends on the PREVIOUS event, which explain() can't re-check
    # (the location memory has already moved on), so hand it the result we got.
    travel = [(TRAVEL_SCORE, r) for r in s["rules_fired"] if r.startswith("impossible travel")]
    return {"event_id": event.get("id"), **s, "reasons": explain(event, extra_rules=travel)}


def main():
    """Demo: train on data/events.json, then show anomaly / rule / final scores + reasons."""
    import json

    # Imported here (not at the top) because explain.py itself imports model.py.
    from ai.explain import explain

    from ai.rules import reset_travel_memory

    with open("data/events.json") as fh:
        events = json.load(fh)
    train([], events)
    elena_avg = get_bundle()["baselines"]["u-elena"]["avg_download_mb"]

    def show(title, event, s):
        print(f"{title}\n    anomaly {s['anomaly']:5}  rule {s['rule']:3}  FINAL {s['final']:5}"
              f"  | {'; '.join(explain(event))}")

    # 1. Normal events: summary over ALL of them + a few examples.
    scores = score_many(events)
    finals = [s["final"] for s in scores]
    n = len(finals)
    print(f"=== {n} normal events ===")
    print(f"  under 30: {sum(f < 30 for f in finals) / n:.0%}   under 50: {sum(f < 50 for f in finals) / n:.0%}"
          f"   70+ (false alarms): {sum(f >= 70 for f in finals)} ({sum(f >= 70 for f in finals) / n:.1%})")
    print("  examples:")
    for e, s in list(zip(events, scores))[:5]:
        name = e["details"].get("display_name", "")
        show(f"  {e['timestamp']} {e['entity']['id']} ({name:8}) {e['event_type']}", e, s)

    # 2. Test events.
    def user_event(uid, name, ts, event_type, details):
        return {"timestamp": ts, "entity": {"type": "user", "id": uid}, "event_type": event_type,
                "details": {"display_name": name, "device": f"laptop-{uid}", **details}}

    def elena(ts, event_type, details):
        return user_event("u-elena", "Elena", ts, event_type, details)

    tests = [
        (f"Elena downloads 1.9x her average ({1.9 * elena_avg:.0f} MB), Tuesday 12:41 -> should be LOW",
         elena("2026-11-24T12:41:00Z", "file_download", {"size_mb": round(1.9 * elena_avg, 1)})),
        ("Elena downloads 800 MB, Tuesday 10:00 (work hours) -> should be HIGH",
         elena("2026-11-24T10:00:00Z", "file_download", {"size_mb": 800})),
        ("Elena logs in from a new country (RU), Tuesday 09:00 -> should be HIGH",
         elena("2026-11-24T09:00:00Z", "login", {"country": "RU", "ip": "95.1.2.3", "success": True})),
        ("Elena opens a honeytoken file, Tuesday 11:00 -> should be 100",
         elena("2026-11-24T11:00:00Z", "honeytoken_access", {"file": "salaries_2026.xlsx", "honeytoken": True})),
        (f"Elena downloads a normal {elena_avg:.0f} MB at 03:00 Romania time on a Tuesday -> should be raised",
         elena("2026-11-24T01:00:00Z", "file_download", {"size_mb": round(elena_avg, 1)})),
        ("Alice (never works weekends) downloads 20 MB on Sunday -> should be raised",
         user_event("u-alice", "Alice", "2026-11-29T11:00:00Z", "file_download", {"size_mb": 20})),
        ("Kira (often works weekends) downloads 60 MB on Sunday -> should be LOW",
         user_event("u-kira", "Kira", "2026-11-29T11:00:00Z", "file_download", {"size_mb": 60})),
    ]
    print("\n=== Test events (times in UTC; Romania = UTC+2) ===")
    for (title, event), s in zip(tests, score_many([e for _, e in tests])):
        show(title, event, s)

    # 3. The two real backend examples, scored IN ORDER with analyze_event().
    backend_examples = [
        {"id": "5f1c2a9e-7b3d-4c1e-9a2f-1d4e8b6c0a11", "timestamp": "2026-12-05T02:00:00Z",
         "source_layer": "physical", "source_id": "reader_02", "entity": {"type": "user", "id": "u-andrei"},
         "event_type": "badge_in", "severity": 0,
         "details": {"method": "ble", "success": True, "reader_id": "reader_02", "zone_id": "server_room",
                     "city": "Cluj-Napoca", "country": "RO", "lat": 46.7712, "lon": 23.6236,
                     "signature_valid": True}},
        {"id": "9b2e4f10-3c5a-4d7e-8f21-6a0c9d3e5b22", "timestamp": "2026-12-05T02:05:00Z",
         "source_layer": "digital", "source_id": "vpn_gateway", "entity": {"type": "user", "id": "u-andrei"},
         "event_type": "vpn_login", "severity": 0,
         "details": {"success": True, "ip": "200.147.67.142", "city": "São Paulo", "country": "BR",
                     "lat": -23.5505, "lon": -46.6333, "device_id": "laptop-unknown-7f"}},
    ]
    reset_travel_memory()   # start the demo with a clean location history
    print("\n=== Backend examples (Andrei) ===")
    scored = []
    for e in backend_examples:
        r = analyze_event(e)
        scored.append({**e, "final": r["final"], "reasons": r["reasons"]})
        print(f"{e['timestamp']} {e['event_type']} {e['details']['city']}  (event_id {r['event_id'][:8]}...)")
        print(f"    anomaly {r['anomaly']:5}  rule {r['rule']:3}  FINAL {r['final']:5}")
        print(f"    rules fired: {r['rules_fired'] or '-'}")
        for reason in r["reasons"]:
            print(f"    - {reason}")

    # 4. Incident summary for the two Andrei events (template if no ANTHROPIC_API_KEY).
    from ai.summarize import summarize
    incident = {"id": "INC-042", "user": "u-andrei",
                "title": "Badge-in followed by VPN login from another continent",
                "score": max(s["final"] for s in scored), "layers": ["physical", "digital"],
                "events": scored}
    print("\n=== Incident summary ===")
    print(summarize(incident))


# Only runs when executed directly, NOT when the backend imports this file.
if __name__ == "__main__":
    main()
