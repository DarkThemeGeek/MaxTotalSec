"""Rules layer: simple "if this, then at least that score" checks.

Why: Isolation Forest only knows "different from normal", not "how much worse".
A download 25x above average, or a login from a new country, should ALWAYS be
high risk, so rules set a minimum score. The final score is:

    final_risk = max(rule_score, anomaly_score)

Score bands: 70+ = alert (red), 50-69 = amber (worth a look, not an alert).

Some rules REMEMBER things between events (events must be scored in time order):
- impossible travel: each user's last known location      -> LOCATIONS_PATH
- shadow AI: each user's last big download                  -> DOWNLOADS_PATH
- honeypot: each attacker IP's recent honeypot actions      -> HONEYPOT_PATH
The memories are saved to small JSON files after every update and loaded again
on first use, so a restart doesn't lose them.

Entities that are NOT users (devices such as an attacker IP, zones) only get the
entity-independent rules: honeypot, honeytoken and fake badge. Personal rules
(download ratio, new country/device, weekend, travel, shadow AI) need a person.
"""

import json
import math
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from ai.features import _parse_time, _user_id, is_user_entity

DOWNLOAD_RATIO_LIMIT = 5      # 5x the user's own average
MAX_TRAVEL_KMH = 900          # faster than a passenger plane = impossible
MIN_TRAVEL_KM = 100           # ignore small jumps (GPS / IP-location noise inside a city)
TRAVEL_SCORE = 85

# Shadow AI: data uploaded to an AI website soon after a big download.
SHADOW_AI_SCORE = 75
BIG_DOWNLOAD_RATIO = 3        # "big" = at least 3x the user's own average
SHADOW_AI_WINDOW_S = 3600     # upload within 1 hour after the big download
AI_DOMAINS = [
    "chatgpt.com", "chat.openai.com", "claude.ai", "gemini.google.com",
    "copilot.microsoft.com", "perplexity.ai", "chat.deepseek.com", "chat.mistral.ai", "poe.com",
]

# Honeypot: fake services (ssh, http) that no real user should ever touch.
HONEYPOT_SCORE = 80
HONEYPOT_ACTIVE_SCORE = 95
HONEYPOT_ACTIVE_COUNT = 3     # 3+ actions by the same attacker IP ...
HONEYPOT_WINDOW_S = 600       # ... within 10 minutes = an active attacker

# Where the memories are saved. Tests point these at a temporary folder (use_memory_dir).
LOCATIONS_PATH = Path("models/last_locations.json")
DOWNLOADS_PATH = Path("models/big_downloads.json")
HONEYPOT_PATH = Path("models/honeypot_activity.json")

# Loaded copies, keyed by file path. Empty = nothing loaded yet (loaded lazily,
# so importing this file does nothing).
_stores = {}


# --- Memories (each saved to a small JSON file) ------------------------------
def _store(path: Path) -> dict:
    """Return the memory saved at `path`, loading it from disk the first time."""
    if path not in _stores:
        try:
            _stores[path] = json.loads(path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            _stores[path] = {}    # no file yet, or a broken file -> start empty
    return _stores[path]


def _save(path: Path) -> None:
    """Write a memory to disk. Write to a temp file first, then rename,
    so a crash mid-write can't leave a half-written (broken) file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(_store(path), indent=1, ensure_ascii=False))
    tmp.replace(path)


def _memory() -> dict:
    """Location memory: {user_id: {"time": ISO string, "lat", "lon", "city"}}."""
    return _store(LOCATIONS_PATH)


def reset_travel_memory() -> None:
    """Forget all remembered locations, also on disk (used by tests and demos)."""
    _stores[LOCATIONS_PATH] = {}
    _save(LOCATIONS_PATH)


def reset_download_memory() -> None:
    """Forget all remembered big downloads, also on disk (used by tests and demos)."""
    _stores[DOWNLOADS_PATH] = {}
    _save(DOWNLOADS_PATH)


def reset_honeypot_memory() -> None:
    """Forget all remembered honeypot actions, also on disk (used by tests and demos)."""
    _stores[HONEYPOT_PATH] = {}
    _save(HONEYPOT_PATH)


def reload_travel_memory() -> None:
    """Drop the in-memory copies so the next check reads the files again
    (simulates a restart; used by tests). Covers all memories."""
    _stores.clear()


def use_memory_dir(folder) -> None:
    """Keep all memory files in `folder` instead of models/ (tests use a temp folder)."""
    global LOCATIONS_PATH, DOWNLOADS_PATH, HONEYPOT_PATH
    LOCATIONS_PATH = Path(folder) / "last_locations.json"
    DOWNLOADS_PATH = Path(folder) / "big_downloads.json"
    HONEYPOT_PATH = Path(folder) / "honeypot_activity.json"
    _stores.clear()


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
    _save(LOCATIONS_PATH)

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


def remember_big_download(event: dict, features: dict) -> None:
    """If this is a big download for this user (>= BIG_DOWNLOAD_RATIO x average),
    remember it (and save), so a later upload to an AI site can be linked to it."""
    if (event.get("event_type") != "file_download" or "timestamp" not in event
            or features["download_ratio"] < BIG_DOWNLOAD_RATIO):
        return
    memory = _store(DOWNLOADS_PATH)
    mb = features.get("download_mb", event.get("details", {}).get("size_mb", 0))
    memory[_user_id(event)] = {"time": _parse_time(event).isoformat(),
                               "mb": mb, "ratio": features["download_ratio"]}
    _save(DOWNLOADS_PATH)


def _upload_domain(event: dict) -> str:
    """Domain an upload went to: details.domain, or the host part of details.url."""
    d = event.get("details", {})
    host = d.get("domain") or urlparse(d.get("url", "")).hostname or ""
    return host.lower().removeprefix("www.")


def check_shadow_ai(event: dict) -> str | None:
    """file_upload to a known AI website within 1 hour AFTER a big download by
    the same user -> description, else None. Only reads the memory."""
    if event.get("event_type") != "file_upload":
        return None
    host = _upload_domain(event)
    if not any(host == d or host.endswith("." + d) for d in AI_DOMAINS):
        return None
    previous = _store(DOWNLOADS_PATH).get(_user_id(event))
    if previous is None:
        return None
    seconds = (_parse_time(event) - datetime.fromisoformat(previous["time"])).total_seconds()
    if not 0 <= seconds <= SHADOW_AI_WINDOW_S:
        return None
    return (f"shadow AI: uploaded files to {host} {seconds / 60:.0f} min after downloading "
            f"{previous['mb']:g} MB ({previous['ratio']:.0f}x user's average)")


def is_honeypot(event: dict) -> bool:
    """A honeypot is a fake service (ssh, http) that no real user should ever touch."""
    return (str(event.get("event_type", "")).startswith("honeypot_")
            or event.get("details", {}).get("honeypot") is True)


def _untrusted(text, limit: int = 60) -> str:
    """Attacker-controlled text (e.g. a honeypot command) -> one short quoted line.
    It is only ever DISPLAYED as data, never interpreted or executed."""
    line = " ".join(str(text).split())
    line = line if len(line) <= limit else line[:limit - 1] + "…"
    return '"' + line.replace('"', "'") + '"'


def _honeypot_ip(event: dict) -> str:
    return str(event.get("details", {}).get("ip") or _user_id(event))


def _honeypot_service(event: dict) -> str:
    d = event.get("details", {})
    return str(d.get("service") or str(event.get("source_id", "")).removeprefix("honeypot_") or "honeypot")


def _honeypot_actions(event: dict, record: bool) -> list[datetime]:
    """Times of this attacker IP's honeypot actions in the 10 minutes up to this event,
    including this one. record=True also saves this event (scoring); record=False only
    reads (explain), adding this event if it isn't stored yet."""
    memory = _store(HONEYPOT_PATH)
    ip, ts = _honeypot_ip(event), _parse_time(event)
    me = {"time": ts.isoformat(), "id": event.get("id")}
    stored = memory.get(ip, [])
    if record:
        # keep only the last 10 minutes, so the file stays small
        stored = [a for a in stored
                  if (ts - datetime.fromisoformat(a["time"])).total_seconds() <= HONEYPOT_WINDOW_S] + [me]
        memory[ip] = stored
        _save(HONEYPOT_PATH)
    elif me not in stored:
        stored = stored + [me]
    times = [datetime.fromisoformat(a["time"]) for a in stored]
    return sorted(t for t in times if 0 <= (ts - t).total_seconds() <= HONEYPOT_WINDOW_S)


def honeypot_hits(event: dict, record: bool) -> list[tuple[int, str, str]]:
    """Honeypot rules for one event: touched -> 80; active attacker -> 95."""
    if not is_honeypot(event):
        return []
    d = event.get("details", {})
    hits = [(HONEYPOT_SCORE, "honeypot", f"honeypot touched: {_honeypot_service(event)} from {_honeypot_ip(event)}")]
    times = _honeypot_actions(event, record)
    if event.get("event_type") == "honeypot_command":
        hits.append((HONEYPOT_ACTIVE_SCORE, "honeypot_active",
                     f"attacker active on honeypot: ran command: {_untrusted(d.get('command', '?'))}"))
    elif len(times) >= HONEYPOT_ACTIVE_COUNT:
        minutes = max(1, round((times[-1] - times[0]).total_seconds() / 60))
        hits.append((HONEYPOT_ACTIVE_SCORE, "honeypot_active",
                     f"attacker active on honeypot: {len(times)} actions in {minutes} min"))
    return hits


# --- All rules together -----------------------------------------------------
def fired_rules(event: dict, features: dict, check_travel: bool = True) -> list[tuple[int, str, str]]:
    """Every rule that fires, as (score, key, short description), highest score first.
    `key` names what the rule looked at, so explain.py can avoid listing it twice.
    check_travel=False skips everything that CHANGES a memory (impossible travel,
    remembering big downloads), so explain() can re-check an event safely."""
    details = event.get("details", {})
    hits = []
    # Entity-independent rules (any entity: user, device, zone).
    if is_honeytoken(event):
        hits.append((100, "honeytoken", "honeytoken accessed"))
    if details.get("signature_valid") is False:
        hits.append((90, "signature", "invalid badge signature (cloned or fake badge)"))
    hits += honeypot_hits(event, record=check_travel)
    if not is_user_entity(event):
        return sorted(hits, key=lambda h: -h[0])   # no personal rules for devices/zones

    # Personal rules (only for users).
    if check_travel:
        travel = check_impossible_travel(event)
        if travel:
            hits.append((TRAVEL_SCORE, "travel", travel))
        remember_big_download(event, features)
    shadow = check_shadow_ai(event)
    if shadow:
        hits.append((SHADOW_AI_SCORE, "shadow_ai", shadow))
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
