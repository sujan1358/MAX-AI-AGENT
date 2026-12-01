"""5. Testing Engine — resource-aware test & lint runner for AI Kingdom."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psutil

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.security import SecurityEngine, SecurityViolation


@dataclass(slots=True)
class TestReport:
    """Structured result from executing tests or checks."""

    command: str
    passed: bool
    exit_code: int
    stdout: str
    stderr: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "passed": self.passed,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }


class TestingEngine:
    """Runs automated tests/linters inside AI Kingdom while respecting laptop RAM limits."""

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

    def check_memory_headroom(self) -> tuple[bool, float]:
        """Ensure system RAM usage is below the configured safety threshold."""
        pct = float(psutil.virtual_memory().percent)
        return pct < self.config.max_ram_percent, pct

    def run_python_tests(
        self,
        target: str | Path | None = None,
        *,
        task_id: int | None = None,
    ) -> TestReport:
        """Run pytest on AI Kingdom backend tests (or a specified path inside root)."""
        ok_ram, ram_pct = self.check_memory_headroom()
        if not ok_ram:
            return TestReport(
                command="pytest",
                passed=False,
                exit_code=-1,
                stdout="",
                stderr=f"Aborted test run: system RAM usage at {ram_pct:.1f}% (>= {self.config.max_ram_percent}%)",
            )

        test_path = Path(target) if target else (self.root / "backend" / "tests")
        check = self.security.validate_path(test_path, allow_protected=True)
        if not check.resolved.exists():
            return TestReport(
                command=f"pytest {check.relpath}",
                passed=True,
                exit_code=0,
                stdout=f"No tests found at {check.relpath} (skipped cleanly).",
                stderr="",
            )

        cmd = [sys.executable, "-m", "pytest", str(check.resolved), "-q", "--tb=short", "-W", "ignore::pytest.PytestDeprecationWarning"]
        proc = subprocess.run(
            cmd,
            cwd=str(self.root),
            capture_output=True,
            text=True,
            timeout=self.config.command_timeout_seconds,
            check=False,
        )
        report = TestReport(
            command=" ".join(cmd),
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=self.security.sanitize_text(proc.stdout[-4000:]),
            stderr=self.security.sanitize_text(proc.stderr[-2000:]),
        )
        self.db.log_audit(
            "testing",
            "run_python_tests",
            task_id=task_id,
            target=check.relpath,
            outcome="ok" if report.passed else "failed",
            details={"exit_code": report.exit_code},
        )
        return report

    def run_syntax_check(self, *, task_id: int | None = None) -> TestReport:
        """Compile-check all Python files under AI Kingdom backend/."""
        backend_dir = self.root / "backend"
        if not backend_dir.is_dir():
            return TestReport("compileall", True, 0, "No backend directory.", "")

        cmd = [sys.executable, "-m", "compileall", "-q", str(backend_dir)]
        proc = subprocess.run(
            cmd,
            cwd=str(self.root),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        report = TestReport(
            command=" ".join(cmd),
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )
        self.db.log_audit(
            "testing",
            "run_syntax_check",
            task_id=task_id,
            target="backend",
            outcome="ok" if report.passed else "failed",
        )
        return report

    def run_safe_command(
        self, args: list[str], *, task_id: int | None = None
    ) -> TestReport:
        """Run a validated project command (blocking destructive patterns)."""
        cmd_str = " ".join(args)
        tier = self.security.classify_command(cmd_str)
        if tier.value == "high":
            raise SecurityViolation(
                f"Blocked high-risk command without KING approval: {cmd_str}"
            )

        proc = subprocess.run(
            args,
            cwd=str(self.root),
            capture_output=True,
            text=True,
            timeout=self.config.command_timeout_seconds,
            check=False,
        )
        return TestReport(
            command=cmd_str,
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=self.security.sanitize_text(proc.stdout[-4000:]),
            stderr=self.security.sanitize_text(proc.stderr[-2000:]),
        )
