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
    discover_routes = [
        r for r in router.routes if isinstance(r, APIRoute) and r.path == "/v1/max/discover"
    ]
    assert len(ui_routes) == 1
    assert len(discover_routes) == 1
    html = __import__("openjarvis.max.routes", fromlist=["_DASHBOARD_HTML"])._DASHBOARD_HTML
    assert "MAX — AI Kingdom Developer Console" in html
    assert "Recent Engine Audit Log" in html
    assert "Discover Work" in html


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


def test_max_agent_multi_file_write_and_patch_step(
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
    monkeypatch.setattr(agent.research, "search_index", lambda *a, **kw: [])
    monkeypatch.setattr(
        agent.reasoning,
        "reason_json",
        lambda *a, **kw: {
            "actions": [
                {
                    "action": "write",
                    "path": "backend/mod.py",
                    "content": "VAL = 1\n",
                    "note": "init",
                },
                {
                    "action": "patch",
                    "path": "backend/mod.py",
                    "target": "VAL = 1",
                    "replacement": "VAL = 2",
                    "note": "bump",
                },
            ]
        },
    )

    out = agent._execute_step(
        1,
        {"title": "Update module", "description": ""},
        {"title": "Write and patch", "action_type": "code"},
        use_llm=True,
    )
    assert "Wrote backend/mod.py" in out
    assert "Patched backend/mod.py" in out
    assert (root / "backend" / "mod.py").read_text(encoding="utf-8") == "VAL = 2\n"


def test_stage2_engines_attached_and_security_gates_enforced(tmp_path: Path) -> None:
    root = tmp_path / "AI_KINGDOM"
    (root / "JARVIS" / "openjarvis" / "src" / "openjarvis" / "max").mkdir(parents=True)
    cfg = load_max_config(root)
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )
    for attr in (
        "performance",
        "orchestrator",
        "vision",
        "dependencies",
        "review",
        "recovery",
        "documentation",
        "self_improvement",
        "visual_ui",
        "voice",
    ):
        assert hasattr(agent, attr)

    tier_self = agent.security.classify_action("self_modification", "modify")
    assert tier_self == RiskTier.HIGH
    tier_max_path = agent.security.classify_action(
        "write_file", target="JARVIS/openjarvis/src/openjarvis/max/agent.py"
    )
    assert tier_max_path == RiskTier.HIGH
    tier_desktop = agent.security.classify_action("desktop_interaction", "click")
    assert tier_desktop == RiskTier.HIGH


def test_stage2_routes_registered() -> None:
    from openjarvis.max.routes import _DASHBOARD_HTML, router

    paths = {route.path for route in router.routes}
    for expected in (
        "/v1/max/perf",
        "/v1/max/deps",
        "/v1/max/vision",
        "/v1/max/review",
        "/v1/max/recover",
        "/v1/max/self-improve",
        "/v1/max/docs-sync",
        "/v1/max/unified",
    ):
        assert expected in paths
    assert "Unified Cycle" in _DASHBOARD_HTML


def test_orchestrator_routing_conflicts_and_delegation(tmp_path: Path) -> None:
    db = _DummyDB()
    from openjarvis.max.orchestration import MultiAgentOrchestrator

    orch = MultiAgentOrchestrator(db)  # type: ignore[arg-type]
    assert orch.route_step_role("research") == "Research"
    assert orch.route_step_role("test") == "Tester"
    assert orch.route_step_role("review") == "IndependentCodeReviewer"
    assert orch.route_step_role("doc") == "Documentation"
    assert orch.route_step_role("code", "Audit security tokens") == "SecurityAuditor"
    assert orch.route_step_role("code", "Design system architecture") == "Architect"
    assert orch.route_step_role("code", "Implement health endpoint") == "Developer"

    conflicts = orch.detect_file_conflicts(
        [
            {"step_index": 0, "payload_json": {"target": "backend/app.py"}},
            {"step_index": 1, "payload_json": {"target": "backend/app.py"}},
        ]
    )
    assert len(conflicts) == 1
    out = orch.delegate(
        task_id=None,
        role="Developer",
        step_title="Build feature",
        fn=lambda: "done",
    )
    assert out.status == "completed"
    assert out.summary == "done"


def test_code_review_engine_approves_clean_and_rejects_broken_or_secret(
    tmp_path: Path,
) -> None:
    root = tmp_path / "AI_KINGDOM"
    (root / "backend").mkdir(parents=True)
    clean_file = root / "backend" / "good.py"
    clean_file.write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")

    cfg = load_max_config(root)
    db = _DummyDB()
    sec = SecurityEngine(cfg, db)  # type: ignore[arg-type]
    reasoning = ReasoningEngine(cfg, sec, engine=_DummyEngine())  # type: ignore[arg-type]
    from openjarvis.max.review import CodeReviewEngine

    reviewer = CodeReviewEngine(cfg, db, sec, reasoning)  # type: ignore[arg-type]
    ok_res = reviewer.review_changes(paths=["backend/good.py"], use_llm=False)
    assert ok_res["verdict"] == "approved"

    bad_file = root / "backend" / "bad.py"
    bad_file.write_text(
        'api_key = "super_secret_token_value"\ndef broken(:\n    pass\n',
        encoding="utf-8",
    )
    bad_res = reviewer.review_changes(paths=["backend/bad.py"], use_llm=False)
    assert bad_res["verdict"] == "rejected"
    assert len(bad_res["findings"]) >= 2


def test_dependency_vision_docs_and_performance_engines(
    tmp_path: Path, monkeypatch: Any
) -> None:
    root = tmp_path / "AI_KINGDOM"
    (root / "JARVIS" / "openjarvis").mkdir(parents=True)
    (root / "JARVIS" / "openjarvis" / "pyproject.toml").write_text(
        '[project]\nname = "openjarvis"\ndependencies = ["fastapi>=0.1"]\n',
        encoding="utf-8",
    )
    ue_dir = root / "game" / "AIKingdom" / "Source" / "AIKingdom"
    ue_dir.mkdir(parents=True)
    (ue_dir / "AIKingdom.Build.cs").write_text(
        'PublicDependencyModuleNames.AddRange(new string[] { "Core", "HTTP", "Json" });',
        encoding="utf-8",
    )
    (ue_dir / "KingdomBackendClient.h").write_text("// header", encoding="utf-8")
    (root / "backend" / "AIKingdom").mkdir(parents=True)
    (root / "backend" / "AIKingdom" / "app.py").write_text(
        '@app.get("/health")\ndef health(): pass\n',
        encoding="utf-8",
    )
    (root / "README.md").write_text("# AI Kingdom\n", encoding="utf-8")
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "architecture.md").write_text(
        "KingdomBackendClient interacts with /health endpoint.", encoding="utf-8"
    )

    cfg = load_max_config(root)
    db = _DummyDB()
    sec = SecurityEngine(cfg, db)  # type: ignore[arg-type]
    from openjarvis.max.dependencies import DependencyIntelligenceEngine
    from openjarvis.max.documentation import DocumentationEngine
    from openjarvis.max.memory import MemoryEngine
    from openjarvis.max.performance import PerformanceOptimizationEngine

    deps = DependencyIntelligenceEngine(cfg, db, sec)  # type: ignore[arg-type]
    report = deps.generate_report(save_to_db=False)
    assert report["unreal"]["modules"] == ["Core", "HTTP", "Json"]

    doc_eng = DocumentationEngine(cfg, db, MemoryEngine(db, sec))  # type: ignore[arg-type]
    sync = doc_eng.check_documentation_sync()
    assert sync["in_sync"] is True

    perf = PerformanceOptimizationEngine(cfg, db)  # type: ignore[arg-type]
    monkeypatch.setattr(perf, "probe_gpu_vram", lambda: (512.0, 4096.0))
    metrics = perf.collect_metrics(save_to_db=False)
    assert metrics["vram_total_mb"] == 4096.0
    assert "num_ctx=" in metrics["recommendation"]


def test_visual_ui_and_voice_gates_and_unified_cycle(
    tmp_path: Path, monkeypatch: Any
) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir(parents=True)
    cfg = load_max_config(root)
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )

    ui_req = agent.visual_ui.request_ui_action("click", "CompileButton")
    assert ui_req["executed"] is False
    assert ui_req["status"] == "pending_king_approval"

    safe_voice = agent.voice.handle_transcript("check project status")
    assert safe_voice["accepted"] is True
    risky_voice = agent.voice.handle_transcript("delete all kingdom tables")
    assert risky_voice["accepted"] is False
    assert risky_voice["status"] == "confirmation_required"

    # Exercise 15-step unified cycle deterministically
    monkeypatch.setattr(agent.performance, "collect_metrics", lambda **kw: {"cpu_percent": 5.0})
    monkeypatch.setattr(agent.recovery, "recover_interrupted", lambda **kw: {"recovered_task_ids": []})
    monkeypatch.setattr(agent.vision, "seed_default_goals", lambda: [{"title": "Goal 1"}])
    monkeypatch.setattr(agent.vision, "check_consistency", lambda: {"consistent": True})
    monkeypatch.setattr(agent, "run_autonomous_cycle", lambda **kw: {"status": "idle"})
    monkeypatch.setattr(agent.documentation, "check_documentation_sync", lambda: {"in_sync": True, "gaps": []})
    monkeypatch.setattr(agent.self_improvement, "analyse_performance", lambda: {"success_rate_pct": 100.0})
    monkeypatch.setattr(agent.reporting, "build_king_report", lambda: {"task_counts": {}})

    unified = agent.run_unified_cycle(use_llm=False)
    assert unified["vision_goals"] == 1
    assert unified["execution"]["status"] == "idle"
    assert unified["documentation_sync"]["in_sync"] is True


def test_max_agent_rejects_failed_independent_code_review(
    tmp_path: Path, monkeypatch: Any
) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir(parents=True)
    cfg = load_max_config(root)
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )
    monkeypatch.setattr(agent.coding, "ensure_task_branch", lambda tid: f"max/task-{tid}")
    monkeypatch.setattr(agent.coding, "current_commit", lambda: "abc1234")
    monkeypatch.setattr(agent.tasks, "get_task", lambda tid: {"id": tid, "title": "Bad", "description": ""})
    monkeypatch.setattr(agent.tasks, "get_steps", lambda tid: [])
    monkeypatch.setattr(agent.planning, "create_plan", lambda *a, **kw: [])
    monkeypatch.setattr(agent.tasks, "save_checkpoint", lambda *a, **kw: 1)
    monkeypatch.setattr(agent.tasks, "update_task_status", lambda *a, **kw: None)
    monkeypatch.setattr(
        agent.review,
        "review_changes",
        lambda **kw: {"verdict": "rejected", "findings": [{"file": "x.py", "issue": "syntax error"}]},
    )

    out = agent.execute_task(99, use_llm=False)
    assert out["status"] == "failed"
    assert "Independent code review rejected" in out["error"]


def test_stage3_multi_model_routing_and_fallback(tmp_path: Path) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir(parents=True)
    cfg = load_max_config(root)
    db = _DummyDB()
    sec = SecurityEngine(cfg, db)  # type: ignore[arg-type]

    class _MultiModelEngine:
        def list_models(self) -> list[str]:
            return ["qwen2.5-coder:3b", "qwen3:4b"]

        def generate(self, messages, *, model: str = "", **kwargs: Any) -> dict[str, Any]:
            return {"content": f"used:{model}", "usage": {}}

    eng = ReasoningEngine(cfg, sec, engine=_MultiModelEngine(), db=db)  # type: ignore[arg-type]
    assert eng.select_model_for_role("Architect") == "qwen3:4b"
    assert eng.select_model_for_role("Developer") == "qwen2.5-coder:3b"
    status = eng.model_status()
    assert "qwen3:4b" in status["installed_models"]
    assert "used:qwen3:4b" == eng.reason("Design schema", role="Architect")

    # Fallback when only qwen2.5-coder:3b exists
    class _SingleModelEngine:
        def list_models(self) -> list[str]:
            return ["qwen2.5-coder:3b"]

        def generate(self, messages, **kwargs: Any) -> dict[str, Any]:
            return {"content": "ok", "usage": {}}

    single = ReasoningEngine(cfg, sec, engine=_SingleModelEngine(), db=db)  # type: ignore[arg-type]
    assert single.select_model_for_role("Architect") == "qwen2.5-coder:3b"


def test_stage3_intelligent_planner_dependencies_and_replan(tmp_path: Path) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir(parents=True)
    cfg = load_max_config(root)
    db = _DummyDB()
    sec = SecurityEngine(cfg, db)  # type: ignore[arg-type]
    from openjarvis.max.memory import MemoryEngine
    from openjarvis.max.planning import PlanningEngine

    mem = MemoryEngine(db, sec)  # type: ignore[arg-type]
    planner = PlanningEngine(db, sec, mem, ReasoningEngine(cfg, sec, engine=_DummyEngine()))  # type: ignore[arg-type]
    steps = planner.create_plan(10, "Build auth endpoint", "FastAPI auth", use_llm=False)
    assert len(steps) == 4
    assert steps[0].assigned_role == "Research"
    assert steps[1].depends_on == [0]
    assert steps[2].acceptance_check != ""

    replanned = planner.replan_remaining_steps(
        10, "Build auth endpoint", 1, "ImportError on passlib", use_llm=False
    )
    assert replanned[0].step_index == 1
    assert replanned[0].assigned_role == "Developer"


def test_stage3_self_healing_repairs_failing_step_cleanly(
    tmp_path: Path, monkeypatch: Any
) -> None:
    root = tmp_path / "AI_KINGDOM"
    (root / "backend").mkdir(parents=True)
    target = root / "backend" / "calc.py"
    target.write_text("VAL = 0\n", encoding="utf-8")

    cfg = load_max_config(root)
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )
    monkeypatch.setattr(agent.coding, "ensure_task_branch", lambda tid: f"max/task-{tid}")
    monkeypatch.setattr(agent.coding, "current_commit", lambda: "abc1234")
    monkeypatch.setattr(agent.tasks, "get_task", lambda tid: {"id": tid, "title": "Fix VAL", "description": ""})
    monkeypatch.setattr(
        agent.tasks,
        "get_steps",
        lambda tid: [
            {
                "step_index": 0,
                "title": "Verify calc value",
                "action_type": "code",
                "risk_tier": "routine",
                "status": "pending",
                "payload_json": {},
            }
        ],
    )
    monkeypatch.setattr(agent.tasks, "update_step_status", lambda *a, **kw: None)
    monkeypatch.setattr(agent.tasks, "update_task_status", lambda *a, **kw: None)
    monkeypatch.setattr(agent.tasks, "save_checkpoint", lambda *a, **kw: 1)
    monkeypatch.setattr(agent.memory, "remember_fact", lambda *a, **kw: 1)
    monkeypatch.setattr(agent.review, "review_changes", lambda **kw: {"verdict": "approved", "findings": []})

    verified_sigs: list[str] = []
    monkeypatch.setattr(
        agent.debugging,
        "mark_solution_verified",
        lambda sig, sol: verified_sigs.append(sig),
    )
    monkeypatch.setattr(
        agent.debugging,
        "propose_repair_action",
        lambda **kw: {
            "signature": "sig123",
            "action": "patch",
            "path": "backend/calc.py",
            "target": "VAL = 0",
            "replacement": "VAL = 42",
            "note": "set VAL=42",
        },
    )

    def _step_exec(tid, t, s, **kw) -> str:
        if "VAL = 42" not in target.read_text(encoding="utf-8"):
            raise RuntimeError("AssertionError: expected VAL = 42")
        return "VAL verified at 42"

    monkeypatch.setattr(agent, "_execute_step", _step_exec)

    res = agent.execute_task(77, use_llm=False)
    assert res["status"] == "completed"
    assert verified_sigs == ["sig123"]
    assert "VAL = 42" in target.read_text(encoding="utf-8")


def test_stage3_brain_throttle_and_loop_circuit_breaker(
    tmp_path: Path, monkeypatch: Any
) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir(parents=True)
    cfg = load_max_config(root)
    cfg.loop_failure_limit = 2
    db = _DummyDB()
    agent = MaxAgent(
        engine=_DummyEngine(),  # type: ignore[arg-type]
        model="qwen2.5-coder:3b",
        max_config=cfg,
        db=db,  # type: ignore[arg-type]
        ensure_db=False,
    )

    # High RAM triggers Brain throttling
    monkeypatch.setattr(
        agent.performance,
        "collect_metrics",
        lambda **kw: {"ram_percent": 98.5},
    )
    throttled = agent.run_autonomous_cycle(discover_if_empty=False, use_llm=False)
    assert throttled["status"] == "throttled"

    # Loop circuit breaker pauses after consecutive failures
    loop_states: list[dict[str, Any]] = []
    monkeypatch.setattr(agent.recovery, "get_loop_state", lambda: {"desired_state": "running"})
    monkeypatch.setattr(
        agent.recovery,
        "update_loop_state",
        lambda **kw: loop_states.append(kw) or {},
    )
    monkeypatch.setattr(
        agent,
        "run_autonomous_cycle",
        lambda **kw: {"status": "failed", "error": "boom"},
    )
    outcomes = agent.run_loop(interval_seconds=0.01, max_cycles=5, use_llm=False)
    assert len(outcomes) == 2
    assert any(st.get("actual_state") == "circuit_breaker" for st in loop_states)


def test_stage3_approval_center_and_routes_registered(
    tmp_path: Path, monkeypatch: Any
) -> None:
    root = tmp_path / "AI_KINGDOM"
    root.mkdir(parents=True)
    cfg = load_max_config(root)
    db = _DummyDB()
    sec = SecurityEngine(cfg, db)  # type: ignore[arg-type]

    aid = sec.request_approval(
        task_id=5,
        action_type="self_modification",
        description="Upgrade planner heuristic",
        diff_preview="+ heuristic()",
        impact_summary="Improves multi-step accuracy",
        affected_files=["openjarvis/max/planning.py"],
        rollback_plan="git checkout planning.py",
    )
    assert aid == 1

    from openjarvis.max.routes import _DASHBOARD_HTML, router

    paths = {route.path for route in router.routes}
    for expected in (
        "/v1/max/memory",
        "/v1/max/models",
        "/v1/max/loop/control",
        "/v1/max/approvals/batch",
    ):
        assert expected in paths
    assert "KING Approval Center & Tasks" in _DASHBOARD_HTML


def test_memory_or_tsquery_tokenizes_multi_word_queries() -> None:
    from openjarvis.max.memory import _build_or_tsquery

    assert _build_or_tsquery("full text search episodic!") == "full | text | search | episodic"
    assert _build_or_tsquery("a !") == ""








