"""Turn one event (a dict) into a few numbers the AI model can learn from.

Models can't read text like "2026-11-23T07:54:00Z", only numbers.
So each event becomes a small dict of numeric "features".

Two kinds of features:
- general:  hour_of_day, is_off_hours, is_weekend, download_mb
- personal: compare the event to THIS user's own baseline (their usual habits):
            hour_distance, unusual_weekend, download_ratio, new_device, new_country
"""

import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# Working hours are 08:00-17:59 ROMANIA time. Anything outside counts as "off hours".
# Timestamps arrive in UTC; _parse_time converts them to local time first, so hours
# and weekends are judged the way employees experience them.
LOCAL_TZ = ZoneInfo("Europe/Bucharest")
WORK_START = 8
WORK_END = 18

# Key for the "everyone together" baseline, used for users we have never seen.
ALL_USERS = "_all"

# Something counts as a "habit" only if it happened on at least this many different days.
# (One late evening or one weekend visit is not yet a habit.)
MIN_HABIT_DAYS = 2


def ignore_weekend() -> bool:
    """Demo setting: MTS_IGNORE_WEEKEND=1 -> treat every event as a weekday when scoring
    (is_weekend = unusual_weekend = 0, so the weekend rule and weekend reason don't fire).
    Default OFF. Read on every call, so it can be switched without restarting."""
    return os.environ.get("MTS_IGNORE_WEEKEND") == "1"


# MTS_IGNORE_HOURS only affects LIVE events: timestamp within this many minutes of "now".
LIVE_WINDOW_MIN = 30


def ignore_hours() -> bool:
    """Demo setting: MTS_IGNORE_HOURS=1 -> LIVE events (timestamp within LIVE_WINDOW_MIN of now)
    get neutral hour features (no "unusual hour", not off-hours), so a pitch held in the evening
    doesn't make every live badge tap look suspicious. Scenario events keep their own (night)
    timestamps in the past and are still scored normally. Default OFF. Read on every call."""
    return os.environ.get("MTS_IGNORE_HOURS") == "1"


def _now() -> datetime:
    """Current time (UTC). A function, so tests can replace it."""
    return datetime.now(timezone.utc)


def is_live(ts: datetime) -> bool:
    """True if the event happened in the last/next LIVE_WINDOW_MIN minutes (i.e. right now)."""
    return abs((_now() - ts).total_seconds()) <= LIVE_WINDOW_MIN * 60


def _parse_time(event: dict) -> datetime:
    # "Z" means UTC; older Python versions need it written as "+00:00".
    utc = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
    return utc.astimezone(LOCAL_TZ)   # e.g. 02:00Z -> 04:00 Romania time


def _user_id(event: dict) -> str:
    return event.get("entity", {}).get("id", "unknown")


def is_user_entity(event: dict) -> bool:
    """True if the event is about a person. Devices (e.g. an attacker IP on a honeypot)
    and zones have no personal baseline, so personal features/rules don't apply.
    A missing entity.type counts as "user" (older internal events don't set it)."""
    return (event.get("entity") or {}).get("type", "user") == "user"


# --- Baselines: learn each user's normal habits -----------------------------
def build_baselines(events: list[dict]) -> dict:
    """Return {user_id: baseline} where a baseline holds that user's usual
    active hours, weekend habit, average download MB, devices and countries.
    Also adds an ALL_USERS baseline (everyone together) as a fallback."""
    groups = {ALL_USERS: []}
    for e in events:
        if not is_user_entity(e):
            continue                     # devices/zones have no personal habits
        groups.setdefault(_user_id(e), []).append(e)
        groups[ALL_USERS].append(e)

    baselines = {}
    for user, evs in groups.items():
        sizes = [e["details"]["size_mb"] for e in evs if "size_mb" in e.get("details", {})]

        # For each hour of the day: on how many different days was the user active then?
        # (Any event type, because people log in early but download all day.)
        days_per_hour = {}
        for e in evs:
            ts = _parse_time(e)
            days_per_hour.setdefault(ts.hour, set()).add(ts.date())
        weekend_days = {_parse_time(e).date() for e in evs if _parse_time(e).weekday() >= 5}

        names = [e["details"]["display_name"] for e in evs if "display_name" in e.get("details", {})]
        baselines[user] = {
            # Readable name like "Elena" (the id is "u-elena"); falls back to the id.
            "display_name": names[0] if names and user != ALL_USERS else user,
            "usual_hours": sorted(h for h, days in days_per_hour.items() if len(days) >= MIN_HABIT_DAYS),
            "works_weekends": len(weekend_days) >= MIN_HABIT_DAYS,
            "avg_download_mb": sum(sizes) / len(sizes) if sizes else 0.0,
            "devices": sorted({e["details"]["device"] for e in evs if "device" in e.get("details", {})}),
            "countries": sorted({e["details"]["country"] for e in evs if "country" in e.get("details", {})}),
        }
    return baselines


def _hour_distance(hour: int, usual_hours: list[int]) -> int:
    """How many hours away from the closest usual hour (0 = inside usual hours).
    Wraps around midnight: 23:00 and 01:00 are 2 hours apart."""
    if not usual_hours:
        return 0
    return min(min(abs(hour - u), 24 - abs(hour - u)) for u in usual_hours)


# --- Features ---------------------------------------------------------------
def extract_features(event: dict, baselines: dict | None = None) -> dict:
    ts = _parse_time(event)
    details = event.get("details", {})

    hour = ts.hour                                                    # 0-23
    is_off_hours = 1 if (hour < WORK_START or hour >= WORK_END) else 0
    is_weekend = 1 if ts.weekday() >= 5 else 0                        # Sat=5, Sun=6
    if ignore_weekend():
        is_weekend = 0                                                # demo setting: every day is a weekday
    download_mb = float(details.get("size_mb", 0))                    # 0 if not a download
    # Demo setting: a live event (happening now) is never judged on its hour.
    neutral_hour = ignore_hours() and is_live(ts)
    if neutral_hour:
        is_off_hours = 0

    features = {
        "hour_of_day": hour,
        "is_off_hours": is_off_hours,
        "is_weekend": is_weekend,
        "download_mb": download_mb,
    }
    if baselines is None:
        return features

    if not is_user_entity(event):
        # Not a person (e.g. an attacker IP): no baseline to compare with -> all neutral.
        # (Before this, an unknown device was compared to "all users" and got
        # "new country for users (DE)" by accident.)
        features.update(hour_distance=0, unusual_weekend=0, download_ratio=0.0, new_device=0, new_country=0)
        return features

    # Personal features: compare to this user's baseline
    # (or to everyone's, if we have never seen this user).
    base = baselines.get(_user_id(event), baselines[ALL_USERS])
    avg = base["avg_download_mb"] or baselines[ALL_USERS]["avg_download_mb"] or 1.0

    features["hour_distance"] = 0 if neutral_hour else _hour_distance(hour, base["usual_hours"])
    # 1 = weekend activity by someone who doesn't usually work weekends.
    features["unusual_weekend"] = 1 if is_weekend and not base["works_weekends"] else 0
    # e.g. 800 MB / 30 MB average = 26.7 ("26.7x more than usual"); 0 if not a download.
    features["download_ratio"] = round(download_mb / avg, 2)
    # 1 = never seen before for this user. 0 if the event has no device/country.
    features["new_device"] = 1 if "device" in details and details["device"] not in base["devices"] else 0
    features["new_country"] = 1 if "country" in details and details["country"] not in base["countries"] else 0
    return features
