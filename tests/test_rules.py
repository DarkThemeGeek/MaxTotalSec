"""Tiny test for ai/rules.py (no trained model needed).

Run from the project root:
    .venv/bin/python -m tests.test_rules
"""

from ai.rules import rule_score

NORMAL = {"download_ratio": 1.2, "new_country": 0, "new_device": 0}


def test_rules():
    plain = {"event_type": "file_download", "details": {}}
    assert rule_score(plain, NORMAL) == (0, [])                                    # nothing fires
    assert rule_score(plain, {**NORMAL, "download_ratio": 5})[0] == 80             # 5x average
    assert rule_score(plain, {**NORMAL, "new_country": 1})[0] == 70
    assert rule_score(plain, {**NORMAL, "new_device": 1})[0] == 60

    honey = {"event_type": "honeytoken_access", "details": {"honeytoken": True}}
    assert rule_score(honey, NORMAL)[0] == 100

    # Several rules at once -> the highest wins, all are listed.
    score, fired = rule_score(plain, {**NORMAL, "new_country": 1, "new_device": 1})
    assert score == 70 and len(fired) == 2


if __name__ == "__main__":
    test_rules()
    print("test_rules passed")
