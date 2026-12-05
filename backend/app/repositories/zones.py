"""SQL for the zones table."""


def get(conn, zone_id: str) -> dict | None:
    return conn.execute("SELECT * FROM zones WHERE id = %s", (zone_id,)).fetchone()


def get_by_reader(conn, reader_id: str) -> dict | None:
    return conn.execute("SELECT * FROM zones WHERE reader_id = %s", (reader_id,)).fetchone()
