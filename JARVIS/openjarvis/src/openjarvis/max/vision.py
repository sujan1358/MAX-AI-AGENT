"""Project Vision Engine — tracks long-term AI Kingdom goals, architecture, and roadmap."""

from __future__ import annotations

from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.research import ResearchEngine

_DEFAULT_KINGDOM_GOALS: tuple[dict[str, Any], ...] = (
    {
        "title": "AI Kingdom FastAPI Backend & PostgreSQL Persistence",
        "domain": "backend",
        "priority": 90,
        "progress_pct": 100,
        "status": "completed",
        "notes": "backend/AIKingdom exposes world, NPC, task, memory, and dashboard endpoints.",
    },
    {
        "title": "Unreal Engine C++ & Blueprint Bridge",
        "domain": "game",
        "priority": 85,
        "progress_pct": 85,
        "status": "active",
        "notes": "C++ bridge classes created; compile & bind UMG widgets inside Unreal Editor.",
    },
    {
        "title": "MAX Level 4 Multi-Agent Autonomous Engineering",
        "domain": "max_core",
        "priority": 95,
        "progress_pct": 90,
        "status": "active",
        "notes": "Unified 15-step lifecycle with independent review, recovery, and KING gates.",
    },
    {
        "title": "Automated Test Coverage & Documentation Sync",
        "domain": "quality",
        "priority": 80,
        "progress_pct": 90,
        "status": "active",
        "notes": "Keep pytest suites and docs/architecture.md synchronized with code.",
    },
)


class ProjectVisionEngine:
    """Maintains holistic project vision, goal tracking, consistency checks, and roadmap."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        research: ResearchEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.research = research
        self.root = config.project_root.resolve()

    def seed_default_goals(self) -> list[dict[str, Any]]:
        """Ensure core AI Kingdom vision goals exist in PostgreSQL."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                for g in _DEFAULT_KINGDOM_GOALS:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.project_goals
                            (title, domain, priority, progress_pct, status, notes)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (title) DO NOTHING
                        """,
                        (
                            g["title"],
                            g["domain"],
                            g["priority"],
                            g["progress_pct"],
                            g["status"],
                            g["notes"],
                        ),
                    )
                cur.execute(
                    f"""
                    SELECT * FROM {self.db.schema}.project_goals
                    ORDER BY priority DESC, id ASC
                    """
                )
                return [dict(r) for r in cur.fetchall()]

    def check_consistency(self) -> dict[str, Any]:
        """Verify alignment across Unreal C++ bridge, FastAPI backend, docs, and .env safety."""
        checks: list[dict[str, Any]] = []
        game_dir = self.root / "game" / "AIKingdom" / "Source" / "AIKingdom"
        backend_dir = self.root / "backend" / "AIKingdom"
        docs_file = self.root / "docs" / "architecture.md"
        env_example = self.root / ".env.example"

        cpp_files = [p.name for p in game_dir.glob("*.cpp")] if game_dir.is_dir() else []
        checks.append(
            {
                "check": "unreal_cpp_bridge_present",
                "ok": "KingdomBridgeSubsystem.cpp" in cpp_files and "KingdomCore.cpp" in cpp_files,
                "detail": f"{len(cpp_files)} C++ files under game/AIKingdom/Source/AIKingdom",
            }
        )
        checks.append(
            {
                "check": "backend_simulation_present",
                "ok": (backend_dir / "app.py").is_file() and (backend_dir / "simulation.py").is_file(),
                "detail": "backend/AIKingdom app.py & simulation.py",
            }
        )
        checks.append(
            {
                "check": "architecture_docs_present",
                "ok": docs_file.is_file() and env_example.is_file(),
                "detail": "docs/architecture.md & .env.example",
            }
        )
        all_ok = all(bool(c["ok"]) for c in checks)
        return {"consistent": all_ok, "checks": checks}

    def get_roadmap(self) -> dict[str, Any]:
        """Return project goals, consistency checks, and current architecture summary."""
        goals = self.seed_default_goals()
        consistency = self.check_consistency()
        arch = self.research.analyse_architecture(save_snapshot=False)
        return {
            "goals": goals,
            "consistency": consistency,
            "architecture_summary": arch["summary"],
            "open_findings": arch["findings"],
        }
