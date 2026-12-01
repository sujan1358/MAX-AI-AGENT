"""Optional Visual Computer Interaction engine for MAX.

Provides workspace-isolated screenshot capture, basic UI state inspection,
and strictly KING-gated mouse/keyboard interaction workflows.
"""

from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from typing import Any

from .config import MaxConfig
from .db import MaxDatabase
from .security import RiskTier, SecurityEngine


class VisualInteractionEngine:
    """Modular, KING-gated visual computer interaction subsystem."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        security: SecurityEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.security = security
        self.screenshot_dir = config.project_root / "max_screenshots"

    def capabilities(self) -> dict[str, Any]:
        """Report available optional visual automation backends."""
        has_pil = importlib.util.find_spec("PIL") is not None
        has_pyautogui = importlib.util.find_spec("pyautogui") is not None
        return {
            "enabled": True,
            "pil_available": has_pil,
            "pyautogui_available": has_pyautogui,
            "screenshot_dir": str(self.screenshot_dir),
            "requires_king_approval_for_input": True,
        }

    def capture_screenshot(self, label: str = "screen") -> dict[str, Any]:
        """Capture a screenshot into `max_screenshots` when PIL ImageGrab is available."""
        safe_label = "".join(ch for ch in label if ch.isalnum() or ch in ("-", "_")) or "screen"
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        target_path = self.screenshot_dir / f"{safe_label}_{timestamp}.png"

        try:
            from PIL import ImageGrab  # type: ignore[import-not-found]
        except Exception:
            return {
                "captured": False,
                "reason": "PIL.ImageGrab not available in current environment",
                "target_path": str(target_path),
            }

        try:
            image = ImageGrab.grab()
            image.save(target_path)
        except Exception as exc:
            return {
                "captured": False,
                "reason": f"Screenshot capture failed: {exc}",
                "target_path": str(target_path),
            }

        self.record_action(
            action_type="screenshot",
            target=str(target_path),
            approved=True,
            outcome="completed",
            screenshot_path=str(target_path),
        )
        return {
            "captured": True,
            "path": str(target_path),
            "width": image.width,
            "height": image.height,
        }

    def request_ui_action(
        self,
        action: str,
        target: str,
        *,
        task_id: int | None = None,
        details: dict[str, Any] | None = None,
        king_approved: bool = False,
    ) -> dict[str, Any]:
        """Gate desktop mouse/keyboard actions behind explicit KING approval."""
        payload = {"action": action, "target": target, **(details or {})}
        if not king_approved:
            approval_id = self.security.request_approval(
                action_type="desktop_interaction",
                description=f"Desktop UI action '{action}' on '{target}'",
                task_id=task_id,
                payload=payload,
                risk_tier=RiskTier.HIGH,
            )
            self.record_action(
                action_type=action,
                target=f"{target} (approval #{approval_id})",
                approved=False,
                outcome="pending_king_approval",
            )
            return {
                "executed": False,
                "status": "pending_king_approval",
                "approval_id": approval_id,
                "reason": "Desktop UI interactions require explicit KING approval.",
            }

        if importlib.util.find_spec("pyautogui") is None:
            self.record_action(
                action_type=action,
                target=target,
                approved=True,
                outcome="backend_unavailable",
            )
            return {
                "executed": False,
                "status": "backend_unavailable",
                "reason": "Optional package 'pyautogui' is not installed.",
            }

        self.record_action(
            action_type=action,
            target=target,
            approved=True,
            outcome="approved_ready",
        )
        return {
            "executed": True,
            "status": "approved_ready",
            "action": action,
            "target": target,
        }

    def record_action(
        self,
        *,
        action_type: str,
        target: str,
        approved: bool,
        outcome: str,
        screenshot_path: str = "",
    ) -> None:
        """Persist a visual interaction audit record in PostgreSQL."""
        try:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.visual_actions
                            (action_type, target_desc, screenshot_path, approved, outcome)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (action_type, target, screenshot_path, approved, outcome),
                    )
        except Exception:
            pass

    def recent_actions(self, limit: int = 20) -> list[dict[str, Any]]:
        """List recent visual interaction records."""
        try:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        SELECT id, action_type, target_desc, screenshot_path, approved, outcome, created_at
                        FROM {self.db.schema}.visual_actions
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                    return [dict(r) for r in cur.fetchall()]
        except Exception:
            return []
