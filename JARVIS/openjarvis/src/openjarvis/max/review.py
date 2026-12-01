"""Independent Code Review Engine — verifies code quality, security, and tests."""

from __future__ import annotations

import ast
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.reasoning import ReasoningEngine
from openjarvis.max.security import SecurityEngine

_HARDCODED_SECRET_RE = re.compile(
    r"""(?:password|secret|api_key|token)\s*=\s*["'][^"']{4,}["']""",
    re.IGNORECASE,
)


class CodeReviewEngine:
    """Performs an independent static + LLM review before changes are finalized."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        security: SecurityEngine,
        reasoning: ReasoningEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.security = security
        self.reasoning = reasoning
        self.root = config.project_root.resolve()

    def _git_changed_files(self) -> list[str]:
        if not (self.root / ".git").exists():
            return []
        proc = subprocess.run(
            ["git", "-C", str(self.root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        paths: list[str] = []
        for line in proc.stdout.splitlines():
            if len(line) > 3:
                paths.append(line[3:].strip().strip('"'))
        return paths

    def review_changes(
        self,
        *,
        task_id: int | None = None,
        paths: list[str] | None = None,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        """Independently review changed files for syntax, secrets, tests, and quality."""
        target_paths = paths if paths is not None else self._git_changed_files()
        findings: list[dict[str, str]] = []
        reviewed_files: list[str] = []

        for rel in target_paths:
            try:
                check = self.security.validate_path(rel, allow_protected=True)
            except Exception as exc:
                findings.append({"severity": "high", "file": rel, "issue": str(exc)})
                continue
            if not check.resolved.is_file():
                continue
            reviewed_files.append(check.relpath)
            text = check.resolved.read_text(encoding="utf-8", errors="replace")

            if check.resolved.suffix == ".py":
                try:
                    ast.parse(text)
                except SyntaxError as syn:
                    findings.append(
                        {
                            "severity": "high",
                            "file": check.relpath,
                            "issue": f"Python syntax error at line {syn.lineno}: {syn.msg}",
                        }
                    )
                if _HARDCODED_SECRET_RE.search(text) and "tests/" not in check.relpath:
                    findings.append(
                        {
                            "severity": "high",
                            "file": check.relpath,
                            "issue": "Possible hardcoded secret literal detected.",
                        }
                    )

        # Check test presence when production Python code changed
        prod_py = [
            f
            for f in reviewed_files
            if f.endswith(".py") and "tests/" not in f and "test_" not in Path(f).name
        ]
        if prod_py and not any("test_" in f for f in reviewed_files):
            has_tests = any((self.root / "backend" / "tests").glob("test_*.py"))
            if not has_tests:
                findings.append(
                    {
                        "severity": "medium",
                        "file": prod_py[0],
                        "issue": "Production Python code changed without automated tests.",
                    }
                )

        if use_llm and reviewed_files:
            llm_review = self.reasoning.reason_json(
                (
                    "Act as an Independent Code Reviewer. Check for logic bugs, security risks, "
                    "and architectural mismatches.\n"
                    f"Changed files: {', '.join(reviewed_files[:10])}\n"
                    'JSON schema: {"verdict": "approved|rejected", "notes": [str]}'
                )
            )
            if llm_review and llm_review.get("verdict") == "rejected":
                for note in llm_review.get("notes", [])[:3]:
                    findings.append(
                        {"severity": "high", "file": "review", "issue": str(note)}
                    )

        high_issues = [f for f in findings if f["severity"] == "high"]
        verdict = "rejected" if high_issues else "approved"
        summary = (
            f"Reviewed {len(reviewed_files)} file(s): {verdict.upper()} "
            f"({len(findings)} finding(s))."
        )

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.code_reviews
                        (task_id, verdict, findings_json, summary)
                    VALUES (%s, %s, %s::jsonb, %s)
                    """,
                    (task_id, verdict, json.dumps(findings), summary),
                )
        self.db.log_audit(
            "code_review",
            "review_changes",
            task_id=task_id,
            target=verdict,
            outcome="ok" if verdict == "approved" else "rejected",
            details={"findings": findings},
        )
        return {
            "verdict": verdict,
            "reviewed_files": reviewed_files,
            "findings": findings,
            "summary": summary,
        }
