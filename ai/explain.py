"""Explain a score: up to 4 human-readable reasons why an event got its score.

Order:
1. Reasons from RULES that fired (highest rule score first): these are what
   pushed the score up for sure.
2. Then ANOMALY reasons: for each feature, ask "what share of NORMAL training
   events was at least this unusual?" and show the rarest ones (< 10%).
A feature already covered by a rule is not listed twice.
Features are personal, so reasons name the user, e.g. "14x above Elena's average".
"""

from ai.adapter import normalize
from ai.features import ALL_USERS, _parse_time, _user_id, extract_features
from ai.model import get_bundle
from ai.rules import fired_rules

# A feature counts as "unusual" if fewer than 10% of normal events look like it.
RARE = 0.10
MAX_REASONS = 4
NO_REASON = "no unusual features, looks like normal activity"


def _share_at_least(values: list[float], x: float) -> float:
    """Share of normal values that are >= x (0.0 = nothing normal was this extreme)."""
    return sum(v >= x for v in values) / len(values) if values else 0.0


def explain(event: dict, extra_rules: list[tuple[int, str]] | None = None) -> list[str]:
    """Return up to 4 reasons. `extra_rules` = [(score, text), ...] for rules that were
    already checked elsewhere and can't be re-checked here (impossible travel: it
    depends on the previous event). analyze_event() passes them in."""
    event = normalize(event)   # backend format -> internal format
    bundle = get_bundle()
    stats, baselines = bundle["stats"], bundle["baselines"]
    f = extract_features(event, baselines)
    ts = _parse_time(event)
    details = event.get("details", {})

    user = _user_id(event)
    known = user in baselines
    base = baselines.get(user, baselines[ALL_USERS])
    who = base["display_name"] if known else "users"  # used in texts like "Elena's average"

    # --- Readable text + rarity for every feature that looks off ------------
    # {key: (share, text)}; smaller share = more unusual. Keys match rules.py.
    found = {}

    if f["hour_distance"] > 0:
        hours = base["usual_hours"]
        found["hour"] = (_share_at_least(stats["hour_distance"], f["hour_distance"]),
                         f"unusual hour for {who} ({ts:%H:%M}), {f['hour_distance']}h "
                         f"outside their usual {hours[0]:02d}:00-{hours[-1]:02d}:59")
    if f["unusual_weekend"]:
        found["unusual_weekend"] = (_share_at_least(stats["unusual_weekend"], 1),
                                    f"weekend ({ts:%A}), {who} doesn't usually work weekends")
    if f["download_ratio"] > 0:
        normal_ratios = [r for r in stats["download_ratio"] if r > 0]  # downloads only
        ratio = f["download_ratio"]
        ratio_txt = f"{ratio:.0f}" if ratio >= 10 else f"{ratio:.1f}"  # "25x" or "1.9x"
        found["download_ratio"] = (_share_at_least(normal_ratios, ratio),
                                   f"download {f['download_mb']:g} MB, {ratio_txt}x above "
                                   f"{who}'s average ({base['avg_download_mb']:.0f} MB)")
    if f["new_device"]:
        found["new_device"] = (_share_at_least(stats["new_device"], 1),
                               f"new device for {who} ({details['device']})")
    if f["new_country"]:
        found["new_country"] = (_share_at_least(stats["new_country"], 1),
                                f"new country for {who} ({details['country']})")

    # --- 1. Rules first (highest score first) --------------------------------
    rules = [(score, key, text) for score, key, text in fired_rules(event, f, check_travel=False)]
    rules += [(score, "extra", text) for score, text in (extra_rules or [])]
    rules.sort(key=lambda r: -r[0])

    extra_text = {  # nicer texts for rules that have no anomaly feature
        "honeytoken": f"honeytoken accessed ({details.get('file', 'bait item')})",
        "signature": f"invalid badge signature at {details.get('reader_id', 'reader')} (cloned or fake badge)",
    }
    reasons, used = [], set()
    for _, key, text in rules:
        if key in found:
            text = found[key][1]                 # readable version, with the user's name
        reasons.append(extra_text.get(key, text))
        used.add(key)

    # --- 2. Then anomaly reasons: rare ones not covered by a rule, rarest first
    rest = sorted((share, text) for key, (share, text) in found.items() if key not in used and share < RARE)
    reasons += [text for _, text in rest]

    return reasons[:MAX_REASONS] or [NO_REASON]
