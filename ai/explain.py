"""Explain a score: the top 2-3 human-readable reasons an event looks unusual.

Idea: for each feature, ask "what share of NORMAL training events was at least
this unusual?". The smaller that share, the stronger the reason.
We show the rarest ones first. Features are personal (compared to the user's
own baseline), so reasons name the user, e.g. "14x above Elena's average".
"""

from ai.features import ALL_USERS, _parse_time, _user_id, extract_features
from ai.model import get_bundle
from ai.rules import is_honeytoken

# A feature counts as "unusual" if fewer than 10% of normal events look like it.
RARE = 0.10
MAX_REASONS = 3


def _share_at_least(values: list[float], x: float) -> float:
    """Share of normal values that are >= x (0.0 = nothing normal was this extreme)."""
    return sum(v >= x for v in values) / len(values) if values else 0.0


def explain(event: dict) -> list[str]:
    bundle = get_bundle()
    stats, baselines = bundle["stats"], bundle["baselines"]
    f = extract_features(event, baselines)
    ts = _parse_time(event)
    details = event.get("details", {})

    user = _user_id(event)
    known = user in baselines
    base = baselines.get(user, baselines[ALL_USERS])
    who = base["display_name"] if known else "users"  # used in texts like "Elena's average"

    candidates = []  # (share, text) pairs; smaller share = more unusual

    # 1. Hour: how far from this user's usual hours?
    if f["hour_distance"] > 0:
        share = _share_at_least(stats["hour_distance"], f["hour_distance"])
        hours = base["usual_hours"]
        candidates.append((share, f"unusual hour for {who} ({ts:%H:%M}), {f['hour_distance']}h "
                                  f"outside their usual {hours[0]:02d}:00-{hours[-1]:02d}:59"))

    # 2. Weekend, but only if this user doesn't usually work weekends.
    if f["unusual_weekend"]:
        share = _share_at_least(stats["unusual_weekend"], 1)
        candidates.append((share, f"weekend ({ts:%A}), {who} doesn't usually work weekends"))

    # 3. Download size compared to the user's OWN average.
    if f["download_ratio"] > 0:
        normal_ratios = [r for r in stats["download_ratio"] if r > 0]  # downloads only
        share = _share_at_least(normal_ratios, f["download_ratio"])
        avg = base["avg_download_mb"]
        ratio = f["download_ratio"]
        ratio_txt = f"{ratio:.0f}" if ratio >= 10 else f"{ratio:.1f}"  # "25x" or "1.9x"
        candidates.append((share, f"download {f['download_mb']:g} MB, {ratio_txt}x "
                                  f"above {who}'s average ({avg:.0f} MB)"))

    # 4. New device / country for this user.
    if f["new_device"]:
        candidates.append((_share_at_least(stats["new_device"], 1),
                           f"new device for {who} ({details['device']})"))
    if f["new_country"]:
        candidates.append((_share_at_least(stats["new_country"], 1),
                           f"new country for {who} ({details['country']})"))

    # 5. Honeytoken: bait file nobody should touch (share 0 = always shown first).
    if is_honeytoken(event):
        candidates.append((0.0, f"honeytoken accessed ({details.get('file', 'bait item')})"))

    # Keep only the rare ones, rarest first, at most 3.
    candidates = sorted(c for c in candidates if c[0] < RARE)
    reasons = [text for _, text in candidates[:MAX_REASONS]]
    return reasons or ["no unusual features, looks like normal activity"]
