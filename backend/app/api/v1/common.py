"""Small helpers shared by the routers."""

import uuid

from fastapi import HTTPException

from backend.app.services.normalizer import InvalidEvent, parse_timestamp


def page(items: list[dict], limit: int, time_key: str) -> dict:
    """Contract pagination: {items, next_cursor}. The cursor is the time of the last item."""
    cursor = items[-1][time_key].isoformat() if len(items) == limit else None
    return {"items": items, "next_cursor": cursor}


def parse_cursor(cursor: str | None):
    if not cursor:
        return None
    try:
        return parse_timestamp(cursor)
    except InvalidEvent:
        raise HTTPException(400, "invalid cursor")


def as_uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(404, "not found")
