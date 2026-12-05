"""Push notifications to the phone app through Expo's push service.
Runs in a background thread so a slow network never blocks the pipeline or the API."""

import logging
import threading

import httpx

log = logging.getLogger(__name__)
EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"


def _send(tokens: list[str], title: str, body: str, data: dict) -> None:
    messages = [{"to": t, "title": title, "body": body, "data": data, "sound": "default", "priority": "high"}
                for t in tokens]
    try:
        response = httpx.post(EXPO_PUSH_URL, json=messages, timeout=5)
        log.info("Push sent to %s device(s): HTTP %s", len(tokens), response.status_code)
    except httpx.HTTPError as exc:
        log.warning("Push failed: %s", exc)


def notify(tokens: list[str], title: str, body: str, data: dict | None = None) -> None:
    if not tokens:
        return
    threading.Thread(target=_send, args=(tokens, title, body, data or {}), daemon=True).start()
