"""Documentation Intelligence Engine — keeps docs synchronized with AI Kingdom."""

from __future__ import annotations

from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.memory import MemoryEngine


class DocumentationEngine:
    """Identifies affected documentation and checks synchronization with implementation."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        memory: MemoryEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.memory = memory
        self.root = config.project_root.resolve()

    def check_documentation_sync(self) -> dict[str, Any]:
        """Inspect README.md and docs/architecture.md against current project components."""
        readme = self.root / "README.md"
        arch_doc = self.root / "docs" / "architecture.md"
        game_dir = self.root / "game" / "AIKingdom" / "Source" / "AIKingdom"
        backend_app = self.root / "backend" / "AIKingdom" / "app.py"

        gaps: list[str] = []
        if not readme.is_file():
            gaps.append("Missing root README.md")
        if not arch_doc.is_file():
            gaps.append("Missing docs/architecture.md")
            return {"in_sync": False, "gaps": gaps}

        arch_text = arch_doc.read_text(encoding="utf-8", errors="ignore")
        if game_dir.is_dir():
            for header in game_dir.glob("Kingdom*.h"):
                cls_stem = header.stem
                if cls_stem not in arch_text:
                    gaps.append(f"Unreal class {cls_stem} not mentioned in docs/architecture.md")

        if backend_app.is_file():
            app_text = backend_app.read_text(encoding="utf-8", errors="ignore")
            for route in ("/world", "/npcs", "/dashboard", "/health"):
                if route in app_text and route not in arch_text:
                    gaps.append(f"Backend route {route} missing from docs/architecture.md")

        in_sync = len(gaps) == 0
        self.db.log_audit(
            "documentation",
            "check_documentation_sync",
            target="docs/architecture.md",
            outcome="ok" if in_sync else "gaps_found",
            details={"gaps": gaps},
        )
        return {"in_sync": in_sync, "gaps": gaps}

    def record_architecture_note(self, title: str, decision: str) -> int:
        """Record an architectural decision note via MemoryEngine."""
        return self.memory.record_decision(
            title,
            decision,
            context="DocumentationEngine sync",
            approved_by_king=False,
        )
