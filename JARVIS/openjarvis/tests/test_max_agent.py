"""Unit tests for MAX (AI Kingdom Autonomous AI Developer)."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from openjarvis.core.registry import AgentRegistry
from openjarvis.max.agent import MaxAgent
from openjarvis.max.coding import CodingEngine
from openjarvis.max.config import MaxConfig, load_max_config
from openjarvis.max.db import _validate_identifier
from openjarvis.max.debugging import _error_signature
from openjarvis.max.reasoning import ReasoningEngine
from openjarvis.max.security import (
    ApprovalRequiredError,
    RiskTier,
    SecurityEngine,
    SecurityViolation,
)


class _DummyCursor:
    def __init__(self, rows: list[dict[str, Any]] | None = None) -> None:
        self._rows = rows or []
        self.executed: list[tuple[str, Any]] = []

    def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else {"id": 1}

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)

    def __enter__(self) -> _DummyCursor:
        return self

    def __exit__(self, *args: Any) -> None:
        return None


class _DummyConn:
    def __init__(self, cursor: _DummyCursor | None = None) -> None:
        self._cursor = cursor or _DummyCursor()

    def cursor(self) -> _DummyCursor:
        return self._cursor

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None

    def close(self) -> None:
        return None


class _DummyDB:
    def __init__(self, schema: str = "max") -> None:
        self.schema = schema
        self.audit_entries: list[dict[str, Any]] = []
        self.conn = _DummyConn()

    @contextmanager
    def connection(self):
        yield self.conn

    def ensure_schema(self) -> None:
        return None

    def set_agent_status(self, status: str) -> None:
        return None

    def log_audit(self, engine_name: str, action: str, **kwargs: Any) -> None:
        self.audit_entries.append({"engine": engine_name, "action": action, **kwargs})


class _DummyEngine:
    def generate(
        self,
        messages,
        *,
        model: str = "",
        **kwargs: Any,
    ) -> dict[str, Any]:
        return {"content": "Woof! Verified AI Kingdom status.", "usage": {}}


def test_max_registered_in_agent_registry() -> None:
    import importlib

    import openjarvis.max.agent as max_agent_mod
    from openjarvis.core.config import load_config

    importlib.reload(max_agent_mod)
    assert AgentRegistry.contains("max")
    cfg = load_config()
    assert cfg.agent.default_agent == "max"
    assert cfg.server.agent == "max"


def test_validate_identifier_rejects_sql_injection() -> None:
    assert _validate_identifier("max") == "max"
    assert _validate_identifier("max_dev_1") == "max_dev_1"
    with pytest.raises(ValueError):
        _validate_identifier("max; DROP TABLE tasks;")
    with pytest.raises(ValueError):
        _validate_identifier("1bad")


def test_security_engine_workspace_jail_and_sensitive_files(tmp_path: Path) -> None:
    root = tmp_path / "AI_KINGDOM"
    (root / "backend").mkdir(parents=True)
    (root / "JARVIS").mkdir(parents=True)
    cfg = MaxConfig(project_root=root)
    sec = SecurityEngine(cfg, _DummyDB())  # type: ignore[arg-type]

    ok = sec.validate_path("backend/app.py")
    assert ok.relpath == "backend/app.py"
    assert not ok.is_protected

    with pytest.raises(SecurityViolation):
        sec.validate_path(tmp_path / "outside.txt")

    with pytest.raises(SecurityViolation):
        sec.validate_path(".env")

    with pytest.raises(SecurityViolation):
        sec.validate_path("JARVIS/secret_change.py", allow_protected=False)

    allowed = sec.validate_path("JARVIS/read_only.py", allow_protected=True)
    assert allowed.is_protected


def test_security_engine_risk_classification() -> None:
    cfg = MaxConfig(project_root=Path.cwd())
    sec = SecurityEngine(cfg, _DummyDB())  # type: ignore[arg-type]

    assert sec.classify_command("pytest backend/tests") == RiskTier.ROUTINE
    assert sec.classify_command("rm -rf backend") == RiskTier.HIGH
    assert sec.classify_command("DROP TABLE tasks;") == RiskTier.HIGH
    assert sec.classify_command("git push origin main --force") == RiskTier.HIGH
    assert sec.classify_action("code", "backend/auth_security.py") == RiskTier.HIGH
    assert sec.classify_action("code", "backend/routes.py") == RiskTier.ROUTINE


def test_coding_engine_blocks_sensitive_edit_for_approval(tmp_path: Path) -> None:
    root = tmp_path / "AI_KINGDOM"
    (root / "backend").mkdir(parents=True)
    cfg = MaxConfig(project_root=root)
    db = _DummyDB()
    sec = SecurityEngine(cfg, db)  # type: ignore[arg-type]
    coding = CodingEngine(cfg, db, sec)  # type: ignore[arg-type]

    rel = coding.write_file("backend/health.py", "def ok():\n    return True\n")
    assert rel == "backend/health.py"
    assert (root / "backend" / "health.py").is_file()

    with pytest.raises(ApprovalRequiredError):
        coding.write_file("backend/auth_config.py", "SECRET = 'x'\n", task_id=1)


def test_error_signature_normalizes_line_numbers() -> None:
    sig1 = _error_signature('File "a.py", line 10, in foo\nValueError: bad')
    sig2 = _error_signature('File "a.py", line 99, in foo\nValueError: bad')
    assert sig1 == sig2


def test_max_agent_single_agent_reasoning_with_dummy_engine(tmp_path: Path) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir()
    cfg = load_max_config(root)
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )
    res = agent.run("Report AI Kingdom status")
    assert "Verified AI Kingdom status" in res.content
    assert res.metadata["agent"] == "max"
    assert isinstance(agent.reasoning, ReasoningEngine)


def test_max_config_reads_ram_percent_override(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("MAX_RAM_PERCENT", "94.5")
    cfg = load_max_config(tmp_path)
    assert cfg.max_ram_percent == 94.5


def test_task_management_retry_and_delete(tmp_path: Path) -> None:
    from openjarvis.max.research import ResearchEngine
    from openjarvis.max.tasks import TaskManagementEngine

    cfg = MaxConfig(project_root=tmp_path)
    db = _DummyDB()
    sec = SecurityEngine(cfg, db)  # type: ignore[arg-type]
    from openjarvis.max.memory import MemoryEngine

    mem = MemoryEngine(db, sec)  # type: ignore[arg-type]
    research = ResearchEngine(cfg, db, sec, mem)  # type: ignore[arg-type]
    mgr = TaskManagementEngine(cfg, db, sec, research)  # type: ignore[arg-type]

    retried = mgr.retry_task(1)
    assert retried["id"] == 1
    assert mgr.delete_task(1) is True


def test_max_agent_run_loop_stops_on_approval(tmp_path: Path, monkeypatch: Any) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir()
    cfg = load_max_config(root)
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )
    monkeypatch.setattr(
        agent,
        "run_autonomous_cycle",
        lambda **kwargs: {"status": "awaiting_approval", "approval_id": 7},
    )
    outcomes = agent.run_loop(interval_seconds=0.1, max_cycles=5, stop_on_approval=True)
    assert len(outcomes) == 1
    assert outcomes[0]["status"] == "awaiting_approval"


def test_coding_engine_push_blocks_tracked_env(tmp_path: Path, monkeypatch: Any) -> None:
    import subprocess

    root = tmp_path / "AI_KINGDOM"
    root.mkdir()
    cfg = MaxConfig(project_root=root)
    db = _DummyDB()
    coding = CodingEngine(cfg, db, SecurityEngine(cfg, db))  # type: ignore[arg-type]

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 0, stdout="backend/app.py\n.env\n", stderr=""
        ),
    )
    with pytest.raises(ValueError, match="sensitive file"):
        coding.push_to_remote(remote="origin", branch="main")


def test_max_routes_dashboard_html_registered() -> None:
    from fastapi.routing import APIRoute
    from openjarvis.max.routes import router

    ui_routes = [
        r for r in router.routes if isinstance(r, APIRoute) and r.path == "/v1/max/ui"
    ]
    assert len(ui_routes) == 1
    assert (
        "MAX — AI Kingdom Developer Console"
        in __import__("openjarvis.max.routes", fromlist=["_DASHBOARD_HTML"])._DASHBOARD_HTML
    )


def test_max_agent_resumes_from_completed_step_checkpoint(
    tmp_path: Path, monkeypatch: Any
) -> None:
    root = tmp_path / "AI_KINGDOM"
    (root / "backend").mkdir(parents=True)
    cfg = load_max_config(root)
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )

    executed_steps: list[int] = []
    monkeypatch.setattr(agent.coding, "ensure_task_branch", lambda tid: f"max/task-{tid}")
    monkeypatch.setattr(agent.coding, "current_commit", lambda: "abc1234")
    monkeypatch.setattr(
        agent.tasks,
        "get_task",
        lambda tid: {"id": tid, "title": "Resume test", "description": ""},
    )
    monkeypatch.setattr(
        agent.tasks,
        "get_steps",
        lambda tid: [
            {"step_index": 0, "title": "Done step", "action_type": "research", "risk_tier": "routine", "status": "done", "payload_json": {}},
            {"step_index": 1, "title": "Pending step", "action_type": "code", "risk_tier": "routine", "status": "pending", "payload_json": {}},
        ],
    )
    monkeypatch.setattr(agent.tasks, "update_step_status", lambda *a, **kw: None)
    monkeypatch.setattr(agent.tasks, "update_task_status", lambda *a, **kw: None)
    monkeypatch.setattr(agent.tasks, "save_checkpoint", lambda *a, **kw: 1)
    monkeypatch.setattr(agent.memory, "remember_fact", lambda *a, **kw: 1)
    monkeypatch.setattr(
        agent,
        "_execute_step",
        lambda tid, t, step, **kw: executed_steps.append(int(step["step_index"])) or "ok",
    )

    result = agent.execute_task(42, use_llm=False)
    assert result["status"] == "completed"
    assert executed_steps == [1]




