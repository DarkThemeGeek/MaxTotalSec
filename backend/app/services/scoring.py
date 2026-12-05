"""Thin wrapper around the Behavioral AI (ai/ package, owned by B).

- init() trains the model at startup (models/ is not on GitHub, see docs/AI_INPUT.md).
- analyze() never crashes the pipeline: if the AI fails, the event is still stored, unscored.
Only the worker calls this: the AI remembers each user's last location (impossible travel),
so events must be scored by ONE process, in time order.
"""

import json
import logging
from pathlib import Path

from backend.app.config import settings

log = logging.getLogger(__name__)
_ready = False

UNSCORED = {"final": None, "anomaly": None, "rule": None, "rules_fired": [], "reasons": []}


def init() -> None:
    global _ready
    from ai.model import train

    path = Path(settings.training_data)
    events = json.loads(path.read_text(encoding="utf-8"))
    log.info("Training the AI on %s normal events from %s ...", len(events), path)
    train([], events)
    _ready = True
    log.info("AI ready")


def analyze(event: dict) -> dict:
    """-> {final, anomaly, rule, rules_fired, reasons} (see docs/AI_INPUT.md)."""
    if not _ready:
        return dict(UNSCORED)
    try:
        from ai.model import analyze_event
        return analyze_event(event)
    except Exception:
        log.exception("AI failed on event %s, storing it unscored", event.get("id"))
        return dict(UNSCORED)
