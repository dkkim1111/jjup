from __future__ import annotations
from pathlib import Path
import psycopg
from jjup.config import settings

_SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def connect(dsn: str | None = None) -> psycopg.Connection:
    return psycopg.connect(dsn or settings.database_url)


def apply_schema(conn: psycopg.Connection) -> None:
    sql = _SCHEMA_PATH.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
