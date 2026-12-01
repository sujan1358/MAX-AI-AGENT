"""Environment-backed configuration for the AI Kingdom FastAPI service."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(dotenv_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not dotenv_path.is_file():
        return values
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        values[key.strip()] = val.strip().strip('"').strip("'")
    return values


@dataclass(slots=True)
class Settings:
    """PostgreSQL and API runtime settings."""

    db_host: str = "localhost"
    db_port: int = 5433
    db_name: str = "ai_kingdom"
    db_user: str = "postgres"
    db_password: str = ""

    @property
    def dsn(self) -> str:
        return (
            f"host={self.db_host} port={self.db_port} "
            f"dbname={self.db_name} user={self.db_user} "
            f"password={self.db_password}"
        )


def load_settings(root: Path | None = None) -> Settings:
    """Load settings from environment variables and ``.env``."""
    project_root = root or Path(__file__).resolve().parents[2]
    dotenv = _load_dotenv(project_root / ".env")

    def _get(name: str, default: str = "") -> str:
        return os.environ.get(name) or dotenv.get(name) or default

    try:
        port = int(_get("AI_KINGDOM_DB_PORT", "5433"))
    except ValueError:
        port = 5433

    return Settings(
        db_host=_get("AI_KINGDOM_DB_HOST", "localhost"),
        db_port=port,
        db_name=_get("AI_KINGDOM_DB_NAME", "ai_kingdom"),
        db_user=_get("AI_KINGDOM_DB_USER", "postgres"),
        db_password=_get("AI_KINGDOM_DB_PASSWORD", _get("PGPASSWORD", "")),
    )
