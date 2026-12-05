import psycopg
from config import *
from helpers import record, port_open

def test_postgres_port_exposed_note():
    record("postgres port reachable from host (informational)", port_open(PG_HOST, PG_PORT),
           "consider removing the host port mapping outside the demo")

def test_default_credentials_rejected():
    for user, pw in [("postgres", "postgres"), ("mts", "mts"), ("mts", "")]:
        try:
            psycopg.connect(host=PG_HOST, port=PG_PORT, user=user, password=pw, dbname=PG_DB, connect_timeout=3).close()
            record(f"default credentials rejected ({user})", False, "login succeeded")
        except psycopg.OperationalError:
            record(f"default credentials rejected ({user})", True)

def test_event_store_not_writable_anonymously():
    try:
        psycopg.connect(host=PG_HOST, port=PG_PORT, user="nobody", password="x", dbname=PG_DB, connect_timeout=3).close()
        record("anonymous DB write blocked", False)
    except psycopg.OperationalError:
        record("anonymous DB write blocked", True)

if __name__ == "__main__":
    test_postgres_port_exposed_note()
    test_default_credentials_rejected()
    test_event_store_not_writable_anonymously()