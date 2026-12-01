"""3. Coding Engine — workspace-jailed file operations and Git checkpointing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.security import ApprovalRequiredError, RiskTier, SecurityEngine


class CodingEngine:
    """Reads, writes, patches files inside AI Kingdom and creates Git checkpoints."""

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

    def read_file(
        self, path: str | Path, *, start_line: int = 1, end_line: int | None = None
    ) -> str:
        """Read a workspace-jailed file safely (blocking sensitive files)."""
        check = self.security.validate_path(path, allow_protected=True)
        text = check.resolved.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        start_idx = max(0, start_line - 1)
        slice_lines = lines[start_idx:end_line]
        return "\n".join(slice_lines)

    def write_file(
        self,
        path: str | Path,
        content: str,
        *,
        task_id: int | None = None,
        allow_protected: bool = False,
    ) -> str:
        """Write a file inside AI Kingdom after security & risk-tier validation."""
        check = self.security.validate_path(path, allow_protected=allow_protected)
        tier = self.security.classify_action("code", check.relpath)
        if tier == RiskTier.HIGH:
            approval_id = self.security.request_approval(
                task_id=task_id,
                action_type="security_sensitive_change",
                description=f"Modify security/deployment-sensitive file: {check.relpath}",
                diff_preview=content[:1000],
                payload={"path": check.relpath},
                risk_tier=RiskTier.HIGH,
            )
            raise ApprovalRequiredError(approval_id, f"Modify {check.relpath}")

        check.resolved.parent.mkdir(parents=True, exist_ok=True)
        check.resolved.write_text(content, encoding="utf-8")
        self.db.log_audit("coding", "write_file", task_id=task_id, target=check.relpath)
        return check.relpath

    def apply_patch(
        self,
        path: str | Path,
        target: str,
        replacement: str,
        *,
        task_id: int | None = None,
    ) -> str:
        """Replace an exact target block in a workspace-jailed file."""
        check = self.security.validate_path(path, allow_protected=False)
        tier = self.security.classify_action("code", check.relpath)
        if tier == RiskTier.HIGH:
            approval_id = self.security.request_approval(
                task_id=task_id,
                action_type="security_sensitive_change",
                description=f"Patch sensitive file: {check.relpath}",
                diff_preview=f"- {target[:400]}\n+ {replacement[:400]}",
                payload={"path": check.relpath},
                risk_tier=RiskTier.HIGH,
            )
            raise ApprovalRequiredError(approval_id, f"Patch {check.relpath}")

        original = check.resolved.read_text(encoding="utf-8")
        if target not in original:
            raise ValueError(f"Target snippet not found in {check.relpath}")
        updated = original.replace(target, replacement, 1)
        check.resolved.write_text(updated, encoding="utf-8")
        self.db.log_audit(
            "coding", "apply_patch", task_id=task_id, target=check.relpath
        )
        return check.relpath

    def _run_git(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def current_commit(self) -> str:
        """Return HEAD commit hash for AI Kingdom repo, or empty string."""
        res = self._run_git(["rev-parse", "--short", "HEAD"])
        return res.stdout.strip() if res.returncode == 0 else ""

    def ensure_task_branch(self, task_id: int) -> str:
        """Switch to or create a safe feature branch ``max/task-<id>``."""
        branch = f"max/task-{task_id}"
        if not (self.root / ".git").exists():
            return ""
        cur = self._run_git(["branch", "--show-current"]).stdout.strip()
        if cur == branch:
            return branch
        exists = self._run_git(["rev-parse", "--verify", branch]).returncode == 0
        cmd = ["checkout", branch] if exists else ["checkout", "-b", branch]
        res = self._run_git(cmd)
        if res.returncode != 0:
            return cur
        return branch

    def git_checkpoint(
        self, message: str, *, task_id: int | None = None
    ) -> dict[str, Any]:
        """Stage safe AI Kingdom changes and create a local Git commit (never pushes)."""
        if not (self.root / ".git").exists():
            return {
                "committed": False,
                "reason": "No .git repository at AI Kingdom root",
            }
        status = self._run_git(["status", "--porcelain"]).stdout.strip()
        if not status:
            return {
                "committed": False,
                "reason": "Working tree clean",
                "commit": self.current_commit(),
            }

        self._run_git(["add", "-A"])
        res = self._run_git(
            [
                "-c",
                "user.name=MAX (AI Kingdom)",
                "-c",
                "user.email=max@aikingdom.local",
                "commit",
                "-m",
                message,
            ]
        )
        commit = self.current_commit()
        self.db.log_audit(
            "coding",
            "git_checkpoint",
            task_id=task_id,
            target=commit,
            outcome="ok" if res.returncode == 0 else "error",
            details={"message": message, "stderr": res.stderr.strip()},
        )
        return {
            "committed": res.returncode == 0,
            "commit": commit,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip(),
        }

    def push_to_remote(
        self,
        *,
        remote: str = "origin",
        branch: str = "main",
        repo_path: Path | None = None,
    ) -> dict[str, Any]:
        """Push verified commits to an approved Git remote without force-pushing."""
        target_repo = (repo_path or self.root).resolve()
        staged = subprocess.run(
            ["git", "-C", str(target_repo), "ls-files"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        for tracked in staged.stdout.splitlines():
            if tracked.strip().endswith(".env") or "/.env" in tracked:
                raise ValueError(f"Refusing to push tracked sensitive file: {tracked}")

        res = subprocess.run(
            ["git", "-C", str(target_repo), "push", remote, branch],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.db.log_audit(
            "coding",
            "git_push",
            target=f"{remote}/{branch}",
            outcome="ok" if res.returncode == 0 else "error",
            details={"stderr": res.stderr.strip()},
        )
        return {
            "pushed": res.returncode == 0,
            "remote": remote,
            "branch": branch,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip(),
        }
