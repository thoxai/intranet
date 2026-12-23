"""PostgreSQL-Datenbankmodul (Context-Manager & Health-Check) über DATABASE_URL."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def get_database_url() -> str:
    """Liest DATABASE_URL aus der Umgebung oder baut sie aus POSTGRES_*-Variablen."""
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        return url

    user = os.getenv("POSTGRES_USER", "").strip()
    password = os.getenv("POSTGRES_PASSWORD", "").strip()
    host = os.getenv("POSTGRES_HOST", "localhost").strip()
    port = os.getenv("POSTGRES_PORT", "5432").strip()
    dbname = os.getenv("POSTGRES_DB", "").strip()

    if user and dbname:
        auth = f"{quote_plus(user)}:{quote_plus(password)}" if password else quote_plus(user)
        return f"postgresql://{auth}@{host}:{port}/{quote_plus(dbname)}"

    raise RuntimeError(
        "DATABASE_URL ist nicht gesetzt (und POSTGRES_USER/POSTGRES_DB fehlen). "
        "Bitte .env im Projektroot anlegen."
    )


@contextmanager
def get_connection(connect_timeout: int = 5) -> Iterator[Any]:
    """Öffnet eine PostgreSQL-Verbindung via psycopg als Context-Manager."""
    import psycopg

    dsn = get_database_url()
    conn = psycopg.connect(dsn, connect_timeout=connect_timeout)
    try:
        yield conn
    finally:
        conn.close()


def check_db_health(connect_timeout: int = 5) -> Dict[str, Any]:
    """Führt `SELECT version();` gegen PostgreSQL aus und liefert den Health-Status."""
    try:
        with get_connection(connect_timeout=connect_timeout) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version();")
                row = cur.fetchone()
        version = row[0] if row else None
        return {"ok": True, "database": "postgresql", "version": version}
    except Exception as exc:
        return {"ok": False, "database": "postgresql", "error": str(exc)}


if __name__ == "__main__":
    import json

    print(json.dumps(check_db_health(), indent=2, ensure_ascii=False))
