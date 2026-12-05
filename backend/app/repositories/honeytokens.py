"""SQL for planted honeytokens and honeypot hits."""

from datetime import datetime


def list_all(conn) -> list[dict]:
    return conn.execute("SELECT * FROM honeytokens ORDER BY id").fetchall()


def mark_triggered(conn, token_id: str, at: datetime) -> None:
    conn.execute(
        "UPDATE honeytokens SET status = 'triggered', last_triggered_at = %s WHERE id = %s",
        (at, token_id),
    )


def rotate(conn, token_id: str) -> dict | None:
    return conn.execute(
        "UPDATE honeytokens SET status = 'armed', last_triggered_at = NULL WHERE id = %s RETURNING *",
        (token_id,),
    ).fetchone()


def hits(conn, limit: int = 100) -> list[dict]:
    """Interactions captured by the honeypot (events tagged by the normalizer)."""
    return conn.execute(
        """
        SELECT id, timestamp, entity_id AS source, event_type, risk_score,
               details->>'service' AS service, details->>'ip' AS ip,
               details->>'command' AS command, details->>'username' AS username
        FROM events WHERE details->>'honeypot' = 'true'
        ORDER BY timestamp DESC LIMIT %s
        """,
        (limit,),
    ).fetchall()
