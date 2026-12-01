"""Quick PostgreSQL connectivity smoke test for AI Kingdom."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def main() -> None:
    _load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    dsn = (
        f"host={os.environ.get('AI_KINGDOM_DB_HOST', 'localhost')} "
        f"port={os.environ.get('AI_KINGDOM_DB_PORT', '5433')} "
        f"dbname={os.environ.get('AI_KINGDOM_DB_NAME', 'ai_kingdom')} "
        f"user={os.environ.get('AI_KINGDOM_DB_USER', 'postgres')} "
        f"password={os.environ.get('AI_KINGDOM_DB_PASSWORD', '')}"
    )
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            print(cur.fetchone()[0])


if __name__ == "__main__":
    main()
