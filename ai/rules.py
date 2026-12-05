"""Rules layer: simple "if this, then at least that score" checks.

Why: Isolation Forest only knows "different from normal", not "how much worse".
A download 25x above average, or a login from a new country, should ALWAYS be
high risk, so rules set a minimum score. The final score is:

    final_risk = max(rule_score, anomaly_score)
"""

DOWNLOAD_RATIO_LIMIT = 5   # 5x the user's own average


def is_honeytoken(event: dict) -> bool:
    """A honeytoken is a fake 'bait' file/credential nobody should ever touch.
    Any access = almost certainly an attacker or insider snooping."""
    return event.get("event_type") == "honeytoken_access" or event.get("details", {}).get("honeytoken") is True


def rule_score(event: dict, features: dict) -> tuple[int, list[str]]:
    """Return (score 0-100, names of the rules that fired).
    `features` must include the personal features (from extract_features with baselines)."""
    hits = []  # (score, rule name)
    if is_honeytoken(event):
        hits.append((100, "honeytoken accessed"))
    if features["download_ratio"] >= DOWNLOAD_RATIO_LIMIT:
        hits.append((80, f"download >= {DOWNLOAD_RATIO_LIMIT}x user's average"))
    if features["new_country"]:
        hits.append((70, "new country"))
    if features["new_device"]:
        hits.append((60, "new device"))

    if not hits:
        return 0, []
    return max(score for score, _ in hits), [name for _, name in hits]
