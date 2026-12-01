"""Configuration loader for MAX (AI Kingdom Autonomous AI Developer)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Tuple


def _parse_dotenv(dotenv_path: Path) -> dict[str, str]:
    """Read key=value pairs from a .env file without mutating os.environ."""
    values: dict[str, str] = {}
    if not dotenv_path.is_file():
        return values
    try:
        for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                values[key] = val
    except OSError:
        return values
    return values


def _default_project_root() -> Path:
    """Resolve AI Kingdom root directory."""
    env_root = os.environ.get("MAX_PROJECT_ROOT", "").strip()
    if env_root:
        return Path(env_root).resolve()
    # Default layout: <AI_KINGDOM>/JARVIS/openjarvis/src/openjarvis/max/config.py
    candidate = Path(__file__).resolve().parents[5]
    if (candidate / "game").is_dir() or (candidate / "backend").is_dir():
        return candidate
    return Path.cwd().resolve()


@dataclass(slots=True)
class MaxConfig:
    """Runtime configuration for the single MAX autonomous developer agent."""

    agent_name: str = "MAX"
    character: str = "Labrador Retriever"
    role: str = "Autonomous AI Developer"
    owner_title: str = "KING"
    autonomy_level: int = 4

    project_root: Path = field(default_factory=_default_project_root)
    protected_relpaths: Tuple[str, ...] = (
        "JARVIS",
        ".git",
        "mongosh-2.14.3-win32-x64",
        "saves",
    )
    ignored_dir_names: Tuple[str, ...] = (
        ".git",
        ".vs",
        ".venv",
        "__pycache__",
        "node_modules",
        "Intermediate",
        "DerivedDataCache",
        "Saved",
        "Binaries",
        "JARVIS",
        "mongosh-2.14.3-win32-x64",
        "saves",
    )

    # Existing PostgreSQL installation (port 5433, ai_kingdom DB)
    pg_host: str = "localhost"
    pg_port: int = 5433
    pg_dbname: str = "ai_kingdom"
    pg_user: str = "postgres"
    pg_password: str = ""
    pg_schema: str = "max"

    # Local-first AI Brain (GTX 1650 4 GB VRAM friendly)
    engine_name: str = "ollama"
    ollama_url: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5-coder:3b"
    fallback_models: Tuple[str, ...] = ("qwen3:4b", "qwen2.5-coder:1.5b", "qwen3:1.7b")
    role_models: Dict[str, Tuple[str, ...]] = field(
        default_factory=lambda: {
            "Architect": ("qwen3:4b", "qwen3:1.7b", "qwen2.5-coder:3b"),
            "Research": ("qwen3:4b", "qwen3:1.7b", "qwen2.5-coder:3b"),
            "Developer": ("qwen2.5-coder:3b", "qwen2.5-coder:1.5b"),
            "Tester": ("qwen2.5-coder:3b", "qwen2.5-coder:1.5b"),
            "SecurityAuditor": ("qwen2.5-coder:3b", "qwen3:4b"),
            "IndependentCodeReviewer": ("qwen2.5-coder:3b", "qwen3:4b"),
            "Documentation": ("qwen3:1.7b", "qwen2.5-coder:3b"),
        }
    )
    num_ctx: int = 8192

    # Resource & loop guardrails (16 GB RAM, 4 GB VRAM)
    max_ram_percent: float = 92.0
    max_turns: int = 20
    max_retries_per_step: int = 3
    max_heal_attempts: int = 2
    loop_failure_limit: int = 3
    approval_ttl_hours: int = 72
    command_timeout_seconds: int = 120

    @property
    def dsn(self) -> str:
        """Build a PostgreSQL connection DSN without logging credentials."""
        pwd = self.pg_password
        return (
            f"host={self.pg_host} port={self.pg_port} "
            f"dbname={self.pg_dbname} user={self.pg_user} "
            f"password={pwd}"
        )


def load_max_config(project_root: Path | str | None = None) -> MaxConfig:
    """Load MAX configuration from environment variables and project .env."""
    root = Path(project_root).resolve() if project_root else _default_project_root()
    dotenv = _parse_dotenv(root / ".env")

    def _get(key: str, default: str = "") -> str:
        return os.environ.get(key) or dotenv.get(key) or default

    port_raw = _get("MAX_PG_PORT", _get("AI_KINGDOM_DB_PORT", "5433"))
    try:
        pg_port = int(port_raw)
    except ValueError:
        pg_port = 5433

    # Fall back to env/dotenv; avoid hardcoding secrets in logs.
    pg_password = _get(
        "MAX_PG_PASSWORD",
        _get("AI_KINGDOM_DB_PASSWORD", _get("PGPASSWORD", "12345")),
    )

    ram_raw = _get("MAX_RAM_PERCENT", "92.0")
    try:
        max_ram_percent = float(ram_raw)
    except ValueError:
        max_ram_percent = 92.0

    return MaxConfig(
        project_root=root,
        pg_host=_get("MAX_PG_HOST", _get("AI_KINGDOM_DB_HOST", "localhost")),
        pg_port=pg_port,
        pg_dbname=_get("MAX_PG_DBNAME", _get("AI_KINGDOM_DB_NAME", "ai_kingdom")),
        pg_user=_get("MAX_PG_USER", _get("AI_KINGDOM_DB_USER", "postgres")),
        pg_password=pg_password,
        pg_schema=_get("MAX_PG_SCHEMA", "max"),
        engine_name=_get("MAX_ENGINE", "ollama"),
        ollama_url=_get("MAX_OLLAMA_URL", "http://127.0.0.1:11434"),
        model=_get("MAX_MODEL", "qwen2.5-coder:3b"),
        max_ram_percent=max_ram_percent,
    )
