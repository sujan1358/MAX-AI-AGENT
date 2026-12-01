"""Dependency Intelligence Engine — inspects Python & Unreal dependencies safely."""

from __future__ import annotations

import importlib.metadata
import json
import re
from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.security import RiskTier, SecurityEngine

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]

_BUILD_CS_MODULES_RE = re.compile(r'new\s+string\[\]\s*\{([^}]+)\}')


class DependencyIntelligenceEngine:
    """Scans Python & Unreal dependencies and gates upgrades behind KING approval."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        security: SecurityEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.security = security
        self.root = config.project_root.resolve()

    def scan_python_dependencies(self) -> dict[str, Any]:
        """Inspect declared dependencies in pyproject.toml vs installed versions."""
        pyproject = self.root / "JARVIS" / "openjarvis" / "pyproject.toml"
        declared: list[str] = []
        if pyproject.is_file():
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            declared = list(data.get("project", {}).get("dependencies", []))

        installed = {
            dist.metadata["Name"].lower(): dist.version
            for dist in importlib.metadata.distributions()
            if dist.metadata.get("Name")
        }

        missing: list[str] = []
        matched: list[dict[str, str]] = []
        for spec in declared:
            pkg = re.split(r"[<>=!~;\[\s]", spec, maxsplit=1)[0].strip().lower()
            if not pkg:
                continue
            ver = installed.get(pkg)
            if ver:
                matched.append({"name": pkg, "spec": spec, "installed": ver})
            else:
                missing.append(spec)

        return {
            "ecosystem": "python",
            "declared_count": len(declared),
            "installed_total": len(installed),
            "matched": matched,
            "missing": missing,
        }

    def scan_unreal_modules(self) -> dict[str, Any]:
        """Inspect Unreal Engine modules declared in AIKingdom.Build.cs."""
        build_cs = (
            self.root
            / "game"
            / "AIKingdom"
            / "Source"
            / "AIKingdom"
            / "AIKingdom.Build.cs"
        )
        modules: list[str] = []
        if build_cs.is_file():
            text = build_cs.read_text(encoding="utf-8", errors="ignore")
            for match in _BUILD_CS_MODULES_RE.finditer(text):
                raw_items = match.group(1)
                for tok in raw_items.split(","):
                    cleaned = tok.strip().strip('"').strip("'")
                    if cleaned:
                        modules.append(cleaned)
        return {"ecosystem": "unreal", "modules": modules, "count": len(modules)}

    def generate_report(self, *, save_to_db: bool = True) -> dict[str, Any]:
        """Produce a combined Python + Unreal dependency intelligence report."""
        py = self.scan_python_dependencies()
        ue = self.scan_unreal_modules()
        summary = (
            f"Python: {len(py['matched'])}/{py['declared_count']} core packages installed "
            f"({len(py['missing'])} missing); Unreal modules: {ue['count']}."
        )
        if save_to_db:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.dependency_reports
                            (ecosystem, package_count, outdated_json, vulnerabilities_json, summary)
                        VALUES ('python+unreal', %s, %s::jsonb, %s::jsonb, %s)
                        """,
                        (
                            py["declared_count"] + ue["count"],
                            json.dumps(py["missing"]),
                            json.dumps([]),
                            summary,
                        ),
                    )
            self.db.log_audit("dependencies", "generate_report", target="python+unreal", details={"summary": summary})
        return {"summary": summary, "python": py, "unreal": ue}

    def propose_upgrade(self, package: str, reason: str) -> int:
        """Never upgrade dependencies silently — queue a KING approval gate."""
        return self.security.request_approval(
            task_id=None,
            action_type="dependency_upgrade",
            description=f"Upgrade dependency '{package}': {reason}",
            payload={"package": package, "reason": reason},
            risk_tier=RiskTier.HIGH,
        )
