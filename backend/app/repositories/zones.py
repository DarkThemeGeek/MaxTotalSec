"""SQL for the zones table."""


def get(conn, zone_id: str) -> dict | None:
    return conn.execute("SELECT * FROM zones WHERE id = %s", (zone_id,)).fetchone()


def get_by_reader(conn, reader_id: str) -> dict | None:
    return conn.execute("SELECT * FROM zones WHERE reader_id = %s", (reader_id,)).fetchone()


def list_zones(conn) -> list[dict]:
    return conn.execute("SELECT * FROM zones ORDER BY id").fetchall()


def set_locked(conn, zone_id: str, locked: bool) -> dict | None:
    return conn.execute(
        "UPDATE zones SET locked = %s WHERE id = %s RETURNING *", (locked, zone_id)
    ).fetchone()
