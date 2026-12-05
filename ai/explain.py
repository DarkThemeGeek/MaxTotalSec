"""Explain a score: the top 2-3 human-readable reasons an event looks unusual.

Idea: for each feature, ask "what share of NORMAL training events was at least
this unusual?". The smaller that share, the stronger the reason.
We show the rarest ones first.
"""

from datetime import datetime

from ai.features import extract_features
from ai.model import get_bundle

# A feature counts as "unusual" if fewer than 10% of normal events look like it.
RARE = 0.10
# Hours need a lower bar: activity is spread over ~10 work hours, so even a
# normal hour like 11:00 holds only ~7% of events. Below 5% = unusual hour.
RARE_HOUR = 0.05
MAX_REASONS = 3


def _percent(share: float) -> str:
    return "never seen in normal data" if share == 0 else f"only {share:.0%} of normal events"


def explain(event: dict) -> list[str]:
    stats = get_bundle()["stats"]
    f = extract_features(event)
    ts = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))

    candidates = []  # (share, text) pairs; smaller share = more unusual

    # 1. Hour of day: how many normal events happened in this same hour?
    hour_share = stats["hour_counts"].get(f["hour_of_day"], 0) / stats["n_events"]
    if hour_share < RARE_HOUR:
        label = "off-hours" if f["is_off_hours"] else "unusual hour"
        candidates.append((hour_share, f"{label} ({ts:%H:%M}), {_percent(hour_share)} at this hour"))

    # 2. Weekend: how common is weekend activity normally?
    if f["is_weekend"] and stats["weekend_share"] < RARE:
        candidates.append((stats["weekend_share"],
                           f"weekend ({ts:%A}), {_percent(stats['weekend_share'])}"))

    # 3. Download size: how many normal downloads were this big or bigger?
    sizes = stats["download_sizes"]
    mb = f["download_mb"]
    if mb > 0 and sizes:
        bigger_share = sum(s >= mb for s in sizes) / len(sizes)
        if bigger_share < RARE:
            avg = sum(sizes) / len(sizes)
            candidates.append((bigger_share,
                               f"download {mb:g} MB, {mb / avg:.0f}x the normal average ({avg:.0f} MB)"))

    # Rarest first, keep at most 3.
    candidates.sort(key=lambda c: c[0])
    reasons = [text for _, text in candidates[:MAX_REASONS]]
    return reasons or ["no unusual features, looks like normal activity"]
