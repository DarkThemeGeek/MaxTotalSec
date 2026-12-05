"""SQL for the badges table."""


def set_status_for(conn, target: str, status: str) -> list[dict]:
    """`target` may be a badge id (b-andrei) or a user id (u-andrei: all of that user's badges)."""
    return conn.execute(
        "UPDATE badges SET status = %s, updated_at = now() WHERE badge_id = %s OR user_id = %s RETURNING *",
        (status, target, target),
    ).fetchall()


def is_active_for_user(conn, user_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM badges WHERE user_id = %s AND status = 'active' LIMIT 1", (user_id,)
    ).fetchone()
    return row is not None
