"""9. Security Engine — workspace jail, secret protection, and KING approval gates."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.security.credential_stripper import CredentialStripper
from openjarvis.security.file_policy import is_sensitive_file


class RiskTier(str, Enum):
    """Action risk tiers governing autonomous execution vs. KING approval."""

    ROUTINE = "routine"
    MEDIUM = "medium"
    HIGH = "high"  # Requires explicit KING approval


class SecurityViolation(PermissionError):
    """Raised when an operation violates MAX's AI Kingdom security policy."""


class ApprovalRequiredError(RuntimeError):
    """Raised when an operation is paused pending explicit KING approval."""

    def __init__(self, approval_id: int, description: str) -> None:
        super().__init__(f"KING approval #{approval_id} required: {description}")
        self.approval_id = approval_id
        self.description = description


_DESTRUCTIVE_PATTERNS = (
    re.compile(r"\brm\s+-rf\b", re.IGNORECASE),
    re.compile(r"\bdel\s+/[sqf]", re.IGNORECASE),
    re.compile(r"\brmdir\s+/s\b", re.IGNORECASE),
    re.compile(r"\bremove-item\b.*-recurse", re.IGNORECASE),
    re.compile(r"\bdrop\s+(table|database|schema)\b", re.IGNORECASE),
    re.compile(r"\btruncate\s+table\b", re.IGNORECASE),
    re.compile(r"\bgit\s+push\b.*--force", re.IGNORECASE),
    re.compile(r"\bgit\s+reset\s+--hard\b", re.IGNORECASE),
    re.compile(r"\bgit\s+clean\s+-fdx?\b", re.IGNORECASE),
)

_HIGH_RISK_ACTION_TYPES = frozenset(
    {
        "destructive_operation",
        "major_architecture_change",
        "security_sensitive_change",
        "public_deployment",
        "external_spending",
        "irreversible_operation",
        "schema_drop",
        "git_push",
        "protected_path_edit",
        "self_modification",
        "dependency_upgrade",
        "desktop_interaction",
        "paid_api",
    }
)


@dataclass(slots=True)
class PathCheck:
    """Result of validating a path against MAX's AI Kingdom workspace jail."""

    resolved: Path
    relpath: str
    is_protected: bool
    is_sensitive: bool


class SecurityEngine:
    """Enforces AI Kingdom scope boundaries, secret redaction, and KING approval gates."""

    def __init__(self, config: MaxConfig, db: MaxDatabase) -> None:
        self.config = config
        self.db = db
        self.root = config.project_root.resolve()
        self._stripper = CredentialStripper()

    def validate_path(
        self, path: str | Path, *, allow_protected: bool = False
    ) -> PathCheck:
        """Ensure *path* resolves strictly inside AI Kingdom and is not a secret file."""
        raw = Path(path)
        candidate = raw if raw.is_absolute() else (self.root / raw)
        resolved = candidate.resolve(strict=False)

        if not resolved.is_relative_to(self.root):
            raise SecurityViolation(
                f"Access denied: {resolved} is outside AI Kingdom root {self.root}"
            )

        relpath = resolved.relative_to(self.root).as_posix()
        sensitive = is_sensitive_file(resolved)
        if sensitive:
            raise SecurityViolation(f"Blocked access to sensitive file: {relpath}")

        is_protected = any(
            relpath == p or relpath.startswith(f"{p}/")
            for p in self.config.protected_relpaths
        )
        if is_protected and not allow_protected:
            raise SecurityViolation(
                f"Protected path requires KING approval before modification: {relpath}"
            )

        return PathCheck(
            resolved=resolved,
            relpath=relpath,
            is_protected=is_protected,
            is_sensitive=sensitive,
        )

    def sanitize_text(self, text: str) -> str:
        """Strip any accidental credentials/tokens before sending to LLM or logs."""
        return self._stripper.strip(text)

    def classify_command(self, command: str) -> RiskTier:
        """Classify a shell/SQL command's risk tier."""
        for pat in _DESTRUCTIVE_PATTERNS:
            if pat.search(command):
                return RiskTier.HIGH
        lower = command.lower()
        if any(
            tok in lower
            for tok in ("git push", "docker push", "npm publish", "twine upload")
        ):
            return RiskTier.HIGH
        if any(tok in lower for tok in ("pip install", "uv add", "winget install")):
            return RiskTier.MEDIUM
        return RiskTier.ROUTINE

    def classify_action(self, action_type: str, target: str = "") -> RiskTier:
        """Classify a development action's risk tier per KING safety rules."""
        if action_type in _HIGH_RISK_ACTION_TYPES:
            return RiskTier.HIGH
        lower_target = target.lower()
        if any(
            kw in lower_target
            for kw in (
                "auth",
                "security",
                "password",
                "secret",
                "credential",
                "deploy",
                "migration",
                "openjarvis/max",
                "openjarvis\\max",
            )
        ):
            return RiskTier.HIGH
        return RiskTier.ROUTINE

    def request_approval(
        self,
        *,
        task_id: int | None,
        action_type: str,
        description: str,
        diff_preview: str = "",
        payload: dict[str, Any] | None = None,
        risk_tier: RiskTier = RiskTier.HIGH,
        impact_summary: str = "",
        affected_files: list[str] | None = None,
        rollback_plan: str = "",
        expires_in_hours: int | None = None,
    ) -> int:
        """Persist a KING approval request with impact & rollback metadata in PostgreSQL."""
        safe_desc = self.sanitize_text(description)
        safe_diff = self.sanitize_text(diff_preview)
        safe_impact = self.sanitize_text(impact_summary)
        safe_rollback = self.sanitize_text(rollback_plan)
        ttl = self.config.approval_ttl_hours if expires_in_hours is None else expires_in_hours
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.approval_requests
                        (task_id, action_type, risk_tier, description, diff_preview,
                         payload_json, impact_summary, affected_files_json, rollback_plan,
                         expires_at, status)
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s::jsonb, %s,
                            NOW() + (%s * INTERVAL '1 hour'), 'pending')
                    RETURNING id
                    """,
                    (
                        task_id,
                        action_type,
                        risk_tier.value,
                        safe_desc,
                        safe_diff,
                        json.dumps(payload or {}),
                        safe_impact,
                        json.dumps(affected_files or []),
                        safe_rollback,
                        max(1, int(ttl)),
                    ),
                )
                approval_id = int(cur.fetchone()["id"])
                if task_id is not None:
                    cur.execute(
                        f"""
                        UPDATE {self.db.schema}.tasks
                        SET status = 'awaiting_approval', updated_at = NOW()
                        WHERE id = %s
                        """,
                        (task_id,),
                    )
        self.db.log_audit(
            "security",
            "approval_requested",
            task_id=task_id,
            target=action_type,
            outcome="pending",
            details={"approval_id": approval_id, "description": safe_desc},
        )
        return approval_id

    def expire_stale_approvals(self) -> int:
        """Mark expired pending approvals as 'expired' cleanly."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.approval_requests
                    SET status = 'expired'
                    WHERE status = 'pending'
                      AND expires_at IS NOT NULL
                      AND expires_at <= NOW()
                    """
                )
                return int(getattr(cur, "rowcount", 0) or 0)

    def decide_approval(
        self,
        approval_id: int,
        *,
        approve: bool,
        decided_by: str = "KING",
        decision_note: str = "",
    ) -> dict[str, Any]:
        """Approve or deny a pending KING approval request and cascade downstream state."""
        new_status = "approved" if approve else "denied"
        safe_note = self.sanitize_text(decision_note)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.approval_requests
                    SET status = %s,
                        decided_by = %s,
                        decision_note = %s,
                        decided_at = NOW()
                    WHERE id = %s AND status = 'pending'
                    RETURNING *
                    """,
                    (new_status, decided_by, safe_note, approval_id),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Pending approval #{approval_id} not found")
                task_id = row.get("task_id")
                if task_id is not None:
                    next_task_status = "queued" if approve else "blocked"
                    cur.execute(
                        f"""
                        UPDATE {self.db.schema}.tasks
                        SET status = %s, updated_at = NOW()
                        WHERE id = %s AND status = 'awaiting_approval'
                        """,
                        (next_task_status, task_id),
                    )
                payload = row.get("payload_json") or {}
                if row.get("action_type") == "self_modification" and isinstance(payload, dict):
                    proposal_ids = payload.get("proposal_ids")
                    if isinstance(proposal_ids, list) and proposal_ids:
                        prop_status = "approved" if approve else "rejected"
                        cur.execute(
                            f"""
                            UPDATE {self.db.schema}.improvement_proposals
                            SET status = %s
                            WHERE id = ANY(%s)
                            """,
                            (prop_status, proposal_ids),
                        )
                if row.get("action_type") in ("major_architecture_change", "self_modification", "dependency_upgrade"):
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.technical_decisions
                            (title, context, decision, consequences, approved_by_king)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            f"KING {new_status}: {row.get('action_type')}",
                            str(row.get("description", ""))[:500],
                            f"{new_status} by {decided_by}",
                            safe_note,
                            approve,
                        ),
                    )
        self.db.log_audit(
            "security",
            f"approval_{new_status}",
            task_id=row.get("task_id"),
            target=str(approval_id),
            details={"decided_by": decided_by, "note": safe_note},
        )
        return dict(row)

    def decide_approvals_batch(
        self,
        approval_ids: list[int],
        *,
        approve: bool,
        decided_by: str = "KING",
        decision_note: str = "",
    ) -> list[dict[str, Any]]:
        """Approve or deny a batch of pending approval IDs safely."""
        results: list[dict[str, Any]] = []
        for aid in approval_ids:
            try:
                results.append(
                    self.decide_approval(
                        int(aid),
                        approve=approve,
                        decided_by=decided_by,
                        decision_note=decision_note,
                    )
                )
            except ValueError:
                continue
        return results

    def list_approvals(
        self, status: str | None = "pending", *, limit: int = 50
    ) -> list[dict[str, Any]]:
        """List KING approval requests (supports specific status or 'all')."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                if status and status.lower() != "all":
                    cur.execute(
                        f"""
                        SELECT id, task_id, action_type, risk_tier, description,
                               diff_preview, impact_summary, affected_files_json,
                               rollback_plan, decision_note, expires_at,
                               status, decided_by, decided_at, created_at
                        FROM {self.db.schema}.approval_requests
                        WHERE status = %s
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (status, limit),
                    )
                else:
                    cur.execute(
                        f"""
                        SELECT id, task_id, action_type, risk_tier, description,
                               diff_preview, impact_summary, affected_files_json,
                               rollback_plan, decision_note, expires_at,
                               status, decided_by, decided_at, created_at
                        FROM {self.db.schema}.approval_requests
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return [dict(r) for r in cur.fetchall()]
