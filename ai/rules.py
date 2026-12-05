"""Rules layer: simple "if this, then at least that score" checks.

Why: Isolation Forest only knows "different from normal", not "how much worse".
A download 25x above average, or a login from a new country, should ALWAYS be
high risk, so rules set a minimum score. The final score is:

    final_risk = max(rule_score, anomaly_score)

Score bands: 70+ = alert (red), 50-69 = amber (worth a look, not an alert).

Note: the impossible-travel rule REMEMBERS each user's last known location.
The memory is saved to LOCATIONS_PATH after every update and loaded again on
first use, so a restart doesn't lose it. Events must be scored in time order.
"""

import json
import math
from datetime import datetime
from pathlib import Path

from ai.features import _parse_time, _user_id

DOWNLOAD_RATIO_LIMIT = 5      # 5x the user's own average
MAX_TRAVEL_KMH = 900          # faster than a passenger plane = impossible
MIN_TRAVEL_KM = 100           # ignore small jumps (GPS / IP-location noise inside a city)
TRAVEL_SCORE = 85

# Where the location memory is saved. Tests point this at a temporary file.
LOCATIONS_PATH = Path("models/last_locations.json")

# Last known location per user: {user_id: {"time": ISO string, "lat", "lon", "city"}}.
# None = not loaded from disk yet (loaded lazily, so importing this file does nothing).
_last_location = None


# --- Location memory (saved to a small JSON file) ---------------------------
def _memory() -> dict:
    """Return the location memory, loading it from disk the first time."""
    global _last_location
    if _last_location is None:
        try:
            _last_location = json.loads(LOCATIONS_PATH.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            _last_location = {}   # no file yet, or a broken file -> start empty
    return _last_location


def _save_memory() -> None:
    """Write the memory to disk. Write to a temp file first, then rename,
    so a crash mid-write can't leave a half-written (broken) file."""
    LOCATIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = LOCATIONS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(_memory(), indent=1, ensure_ascii=False))
    tmp.replace(LOCATIONS_PATH)


def reset_travel_memory() -> None:
    """Forget all remembered locations, also on disk (used by tests and demos)."""
    global _last_location
    _last_location = {}
    _save_memory()


def reload_travel_memory() -> None:
    """Drop the in-memory copy so the next check reads the file again
    (simulates a restart; used by tests)."""
    global _last_location
    _last_location = None


# --- Individual checks ------------------------------------------------------
def is_honeytoken(event: dict) -> bool:
    """A honeytoken is a fake 'bait' file/credential nobody should ever touch.
    Any access = almost certainly an attacker or insider snooping."""
    return event.get("event_type") == "honeytoken_access" or event.get("details", {}).get("honeytoken") is True


def _distance_km(lat1, lon1, lat2, lon2) -> float:
    """Straight-line distance between two points on Earth ("haversine" formula)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))   # 6371 km = Earth's radius


def check_impossible_travel(event: dict) -> str | None:
    """Compare this event's location with the user's last known location.
    Returns a description if the user would have had to travel faster than
    MAX_TRAVEL_KMH, else None. Always updates (and saves) the remembered location."""
    d = event.get("details", {})
    if d.get("lat") is None or d.get("lon") is None:
        return None                                   # no location -> can't check
    user, ts = _user_id(event), _parse_time(event)
    memory = _memory()
    previous = memory.get(user)
    memory[user] = {"time": ts.isoformat(), "lat": d["lat"], "lon": d["lon"], "city": d.get("city", "?")}
    _save_memory()

    if previous is None:
        return None
    prev_ts = datetime.fromisoformat(previous["time"])
    km = _distance_km(previous["lat"], previous["lon"], d["lat"], d["lon"])
    if km < MIN_TRAVEL_KM:
        return None
    seconds = abs((ts - prev_ts).total_seconds())
    speed = km / max(seconds / 3600, 1 / 60)          # at least 1 minute
    if speed <= MAX_TRAVEL_KMH:
        return None
    return (f"impossible travel: {previous['city']} -> {d.get('city', '?')}, {km:,.0f} km "
            f"in {seconds / 60:.0f} min (~{speed:,.0f} km/h)")


# --- All rules together -----------------------------------------------------
def fired_rules(event: dict, features: dict, check_travel: bool = True) -> list[tuple[int, str, str]]:
    """Every rule that fires, as (score, key, short description), highest score first.
    `key` names what the rule looked at, so explain.py can avoid listing it twice.
    check_travel=False skips impossible travel (it changes the location memory)."""
    details = event.get("details", {})
    hits = []
    if is_honeytoken(event):
        hits.append((100, "honeytoken", "honeytoken accessed"))
    if details.get("signature_valid") is False:
        hits.append((90, "signature", "invalid badge signature (cloned or fake badge)"))
    if check_travel:
        travel = check_impossible_travel(event)
        if travel:
            hits.append((TRAVEL_SCORE, "travel", travel))
    if features["download_ratio"] >= DOWNLOAD_RATIO_LIMIT:
        hits.append((80, "download_ratio", f"download >= {DOWNLOAD_RATIO_LIMIT}x user's average"))
    if features["new_country"]:
        hits.append((70, "new_country", "new country"))
    if features["new_device"]:
        hits.append((60, "new_device", "new device"))
    if features.get("unusual_weekend"):
        hits.append((50, "unusual_weekend", "weekend activity, user doesn't usually work weekends"))
    return sorted(hits, key=lambda h: -h[0])


def rule_score(event: dict, features: dict) -> tuple[int, list[str]]:
    """Return (score 0-100, descriptions of the rules that fired).
    `features` must include the personal features (from extract_features with baselines)."""
    hits = fired_rules(event, features)
    if not hits:
        return 0, []
    return hits[0][0], [text for _, _, text in hits]
