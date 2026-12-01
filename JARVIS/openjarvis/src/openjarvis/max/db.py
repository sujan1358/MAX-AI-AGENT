"""PostgreSQL persistence layer for MAX.

Uses the existing PostgreSQL ``ai_kingdom`` database (preserving ``public.*``
tables and syncing MAX's agent status, tasks, memories, conversations, and
activity logs with them) while creating a dedicated ``max`` schema for
structured Level 4 autonomous engineering state.
"""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from typing import Any, Iterator

from openjarvis.max.config import MaxConfig

logger = logging.getLogger(__name__)

_SCHEMA_DDL = """
CREATE SCHEMA IF NOT EXISTS {schema};

CREATE TABLE IF NOT EXISTS {schema}.tasks (
    id              BIGSERIAL PRIMARY KEY,
    title           TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    source          TEXT NOT NULL DEFAULT 'king',
    priority        INTEGER NOT NULL DEFAULT 50,
    status          TEXT NOT NULL DEFAULT 'queued',
    risk_tier       TEXT NOT NULL DEFAULT 'routine',
    branch_name     TEXT NOT NULL DEFAULT '',
    current_step    INTEGER NOT NULL DEFAULT 0,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    max_attempts    INTEGER NOT NULL DEFAULT 3,
    last_error      TEXT NOT NULL DEFAULT '',
    result_summary  TEXT NOT NULL DEFAULT '',
    public_task_id  INTEGER,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS {schema}.task_steps (
    id              BIGSERIAL PRIMARY KEY,
    task_id         BIGINT NOT NULL REFERENCES {schema}.tasks(id) ON DELETE CASCADE,
    step_index      INTEGER NOT NULL,
    title           TEXT NOT NULL,
    action_type     TEXT NOT NULL DEFAULT 'code',
    risk_tier       TEXT NOT NULL DEFAULT 'routine',
    status          TEXT NOT NULL DEFAULT 'pending',
    payload_json    JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    output_summary  TEXT NOT NULL DEFAULT '',
    error           TEXT NOT NULL DEFAULT '',
    started_at      TIMESTAMPTZ,
    finished_at     TIMESTAMPTZ,
    UNIQUE(task_id, step_index)
);

CREATE TABLE IF NOT EXISTS {schema}.checkpoints (
    id              BIGSERIAL PRIMARY KEY,
    task_id         BIGINT NOT NULL REFERENCES {schema}.tasks(id) ON DELETE CASCADE,
    phase           TEXT NOT NULL,
    state_json      JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    git_commit      TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.memory_facts (
    id              BIGSERIAL PRIMARY KEY,
    category        TEXT NOT NULL,
    subject         TEXT NOT NULL,
    content         TEXT NOT NULL,
    trust_tier      TEXT NOT NULL DEFAULT 'trusted',
    source_task_id  BIGINT REFERENCES {schema}.tasks(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(category, subject, content)
);

CREATE TABLE IF NOT EXISTS {schema}.architecture_snapshots (
    id              BIGSERIAL PRIMARY KEY,
    summary         TEXT NOT NULL,
    components_json JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    git_commit      TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.technical_decisions (
    id              BIGSERIAL PRIMARY KEY,
    title           TEXT NOT NULL,
    context         TEXT NOT NULL DEFAULT '',
    decision        TEXT NOT NULL,
    consequences    TEXT NOT NULL DEFAULT '',
    approved_by_king BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.errors_and_solutions (
    id              BIGSERIAL PRIMARY KEY,
    error_signature TEXT NOT NULL UNIQUE,
    error_message   TEXT NOT NULL,
    file_path       TEXT NOT NULL DEFAULT '',
    root_cause      TEXT NOT NULL DEFAULT '',
    solution        TEXT NOT NULL DEFAULT '',
    verified        BOOLEAN NOT NULL DEFAULT FALSE,
    times_seen      INTEGER NOT NULL DEFAULT 1,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.approval_requests (
    id              BIGSERIAL PRIMARY KEY,
    task_id         BIGINT REFERENCES {schema}.tasks(id) ON DELETE CASCADE,
    action_type     TEXT NOT NULL,
    risk_tier       TEXT NOT NULL DEFAULT 'high',
    description     TEXT NOT NULL,
    diff_preview    TEXT NOT NULL DEFAULT '',
    payload_json    JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    status          TEXT NOT NULL DEFAULT 'pending',
    decided_by      TEXT NOT NULL DEFAULT '',
    decided_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.file_index (
    file_path       TEXT PRIMARY KEY,
    language        TEXT NOT NULL DEFAULT '',
    sha256          TEXT NOT NULL,
    size_bytes      BIGINT NOT NULL DEFAULT 0,
    symbols_json    JSONB NOT NULL DEFAULT '[]'::jsonb,
    summary         TEXT NOT NULL DEFAULT '',
    indexed_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.audit_logs (
    id              BIGSERIAL PRIMARY KEY,
    task_id         BIGINT REFERENCES {schema}.tasks(id) ON DELETE SET NULL,
    engine_name     TEXT NOT NULL,
    action          TEXT NOT NULL,
    target          TEXT NOT NULL DEFAULT '',
    outcome         TEXT NOT NULL DEFAULT 'ok',
    details_json    JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.improvement_proposals (
    id              BIGSERIAL PRIMARY KEY,
    category        TEXT NOT NULL DEFAULT 'strategy',
    title           TEXT NOT NULL,
    analysis        TEXT NOT NULL DEFAULT '',
    proposal        TEXT NOT NULL,
    requires_king_approval BOOLEAN NOT NULL DEFAULT TRUE,
    status          TEXT NOT NULL DEFAULT 'proposed',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.agent_runs (
    id              BIGSERIAL PRIMARY KEY,
    task_id         BIGINT REFERENCES {schema}.tasks(id) ON DELETE CASCADE,
    agent_role      TEXT NOT NULL,
    step_title      TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'completed',
    duration_ms     INTEGER NOT NULL DEFAULT 0,
    output_summary  TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.project_goals (
    id              BIGSERIAL PRIMARY KEY,
    title           TEXT NOT NULL UNIQUE,
    domain          TEXT NOT NULL DEFAULT 'ai_kingdom',
    priority        INTEGER NOT NULL DEFAULT 50,
    progress_pct    INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'active',
    notes           TEXT NOT NULL DEFAULT '',
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.code_reviews (
    id              BIGSERIAL PRIMARY KEY,
    task_id         BIGINT REFERENCES {schema}.tasks(id) ON DELETE CASCADE,
    verdict         TEXT NOT NULL,
    reviewer_role   TEXT NOT NULL DEFAULT 'IndependentCodeReviewer',
    findings_json   JSONB NOT NULL DEFAULT '[]'::jsonb,
    summary         TEXT NOT NULL DEFAULT '',
    reviewed_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.dependency_reports (
    id              BIGSERIAL PRIMARY KEY,
    ecosystem       TEXT NOT NULL,
    package_count   INTEGER NOT NULL DEFAULT 0,
    outdated_json   JSONB NOT NULL DEFAULT '[]'::jsonb,
    vulnerabilities_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    summary         TEXT NOT NULL DEFAULT '',
    scanned_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.performance_metrics (
    id              BIGSERIAL PRIMARY KEY,
    cpu_percent     DOUBLE PRECISION NOT NULL DEFAULT 0,
    ram_percent     DOUBLE PRECISION NOT NULL DEFAULT 0,
    ram_available_mb DOUBLE PRECISION NOT NULL DEFAULT 0,
    vram_used_mb    DOUBLE PRECISION NOT NULL DEFAULT 0,
    vram_total_mb   DOUBLE PRECISION NOT NULL DEFAULT 0,
    recommendation  TEXT NOT NULL DEFAULT '',
    recorded_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.visual_actions (
    id              BIGSERIAL PRIMARY KEY,
    action_type     TEXT NOT NULL,
    target_desc     TEXT NOT NULL DEFAULT '',
    screenshot_path TEXT NOT NULL DEFAULT '',
    approved        BOOLEAN NOT NULL DEFAULT FALSE,
    outcome         TEXT NOT NULL DEFAULT 'pending',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Stage 3 Additive Tables & Columns
CREATE TABLE IF NOT EXISTS {schema}.memory_episodes (
    id                 BIGSERIAL PRIMARY KEY,
    task_id            BIGINT REFERENCES {schema}.tasks(id) ON DELETE SET NULL,
    title              TEXT NOT NULL,
    outcome            TEXT NOT NULL DEFAULT 'completed',
    lesson_summary     TEXT NOT NULL,
    files_changed_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    importance_score   DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    access_count       INTEGER NOT NULL DEFAULT 0,
    last_accessed_at   TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {schema}.loop_state (
    id                    INTEGER PRIMARY KEY DEFAULT 1,
    desired_state         TEXT NOT NULL DEFAULT 'stopped',
    actual_state          TEXT NOT NULL DEFAULT 'idle',
    cycle_count           INTEGER NOT NULL DEFAULT 0,
    consecutive_failures  INTEGER NOT NULL DEFAULT 0,
    cooldown_until        TIMESTAMPTZ,
    last_error            TEXT NOT NULL DEFAULT '',
    last_summary_json     JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    last_heartbeat_at     TIMESTAMPTZ,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO {schema}.loop_state (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS {schema}.model_telemetry (
    id              BIGSERIAL PRIMARY KEY,
    task_id         BIGINT REFERENCES {schema}.tasks(id) ON DELETE SET NULL,
    role            TEXT NOT NULL DEFAULT 'Developer',
    model_name      TEXT NOT NULL,
    num_ctx         INTEGER NOT NULL DEFAULT 8192,
    duration_ms     INTEGER NOT NULL DEFAULT 0,
    success         BOOLEAN NOT NULL DEFAULT TRUE,
    error_message   TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE {schema}.tasks ADD COLUMN IF NOT EXISTS cooldown_until TIMESTAMPTZ;
ALTER TABLE {schema}.tasks ADD COLUMN IF NOT EXISTS goal_id BIGINT;

ALTER TABLE {schema}.task_steps ADD COLUMN IF NOT EXISTS assigned_role TEXT NOT NULL DEFAULT 'Developer';
ALTER TABLE {schema}.task_steps ADD COLUMN IF NOT EXISTS depends_on_json JSONB NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE {schema}.task_steps ADD COLUMN IF NOT EXISTS acceptance_check TEXT NOT NULL DEFAULT '';
ALTER TABLE {schema}.task_steps ADD COLUMN IF NOT EXISTS complexity TEXT NOT NULL DEFAULT 'medium';
ALTER TABLE {schema}.task_steps ADD COLUMN IF NOT EXISTS heal_attempts INTEGER NOT NULL DEFAULT 0;

ALTER TABLE {schema}.memory_facts ADD COLUMN IF NOT EXISTS importance_score DOUBLE PRECISION NOT NULL DEFAULT 1.0;
ALTER TABLE {schema}.memory_facts ADD COLUMN IF NOT EXISTS access_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE {schema}.memory_facts ADD COLUMN IF NOT EXISTS last_accessed_at TIMESTAMPTZ;

ALTER TABLE {schema}.approval_requests ADD COLUMN IF NOT EXISTS impact_summary TEXT NOT NULL DEFAULT '';
ALTER TABLE {schema}.approval_requests ADD COLUMN IF NOT EXISTS affected_files_json JSONB NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE {schema}.approval_requests ADD COLUMN IF NOT EXISTS rollback_plan TEXT NOT NULL DEFAULT '';
ALTER TABLE {schema}.approval_requests ADD COLUMN IF NOT EXISTS decision_note TEXT NOT NULL DEFAULT '';
ALTER TABLE {schema}.approval_requests ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_{schema}_tasks_status_prio
    ON {schema}.tasks (status, priority DESC, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_{schema}_approvals_status
    ON {schema}.approval_requests (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_{schema}_memory_facts_fts
    ON {schema}.memory_facts USING GIN (to_tsvector('english', category || ' ' || subject || ' ' || content));
CREATE INDEX IF NOT EXISTS idx_{schema}_memory_episodes_fts
    ON {schema}.memory_episodes USING GIN (to_tsvector('english', title || ' ' || lesson_summary));
"""


def _validate_identifier(name: str) -> str:
    """Validate a PostgreSQL schema identifier to prevent SQL injection."""
    if (
        not name
        or not all(ch.isalnum() or ch == "_" for ch in name)
        or name[0].isdigit()
    ):
        raise ValueError(f"Invalid PostgreSQL identifier: {name!r}")
    return name


class MaxDatabase:
    """PostgreSQL connection and schema manager for MAX."""

    def __init__(self, config: MaxConfig) -> None:
        self.config = config
        self.schema = _validate_identifier(config.pg_schema)

    def _connect(self) -> Any:
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(self.config.dsn, row_factory=dict_row)

    @contextmanager
    def connection(self) -> Iterator[Any]:
        """Yield a PostgreSQL connection that commits on clean exit."""
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ensure_schema(self) -> None:
        """Create MAX schema/tables idempotently and ensure MAX row in public.agents."""
        ddl = _SCHEMA_DDL.format(schema=self.schema)
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)
                self._ensure_public_agent(cur)

    def _ensure_public_agent(self, cur: Any) -> int | None:
        """Ensure MAX exists in public.agents if that table is present."""
        cur.execute("SELECT to_regclass('public.agents') AS tbl")
        row = cur.fetchone()
        if not row or not row.get("tbl"):
            return None
        cur.execute(
            "SELECT id FROM public.agents WHERE name = %s", (self.config.agent_name,)
        )
        existing = cur.fetchone()
        if existing:
            return int(existing["id"])
        cur.execute(
            """
            INSERT INTO public.agents (name, role, status)
            VALUES (%s, %s, 'Idle')
            RETURNING id
            """,
            (self.config.agent_name, self.config.role),
        )
        created = cur.fetchone()
        return int(created["id"]) if created else None

    def get_public_agent_id(self) -> int | None:
        """Return MAX's row ID in public.agents, if the table exists."""
        with self.connection() as conn:
            with conn.cursor() as cur:
                return self._ensure_public_agent(cur)

    def set_agent_status(self, status: str) -> None:
        """Update MAX's status in public.agents (Idle/Working/Thinking/Error/Offline)."""
        allowed = {"Idle", "Working", "Thinking", "Collaborating", "Offline", "Error"}
        if status not in allowed:
            status = "Working"
        with self.connection() as conn:
            with conn.cursor() as cur:
                agent_id = self._ensure_public_agent(cur)
                if agent_id is not None:
                    cur.execute(
                        "UPDATE public.agents SET status = %s WHERE id = %s",
                        (status, agent_id),
                    )

    def log_audit(
        self,
        engine_name: str,
        action: str,
        *,
        task_id: int | None = None,
        target: str = "",
        outcome: str = "ok",
        details: dict[str, Any] | None = None,
    ) -> None:
        """Persist an audit entry in max.audit_logs and mirror summary to public.activity_logs."""
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.schema}.audit_logs
                        (task_id, engine_name, action, target, outcome, details_json)
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        task_id,
                        engine_name,
                        action,
                        target,
                        outcome,
                        json.dumps(details or {}),
                    ),
                )
                cur.execute("SELECT to_regclass('public.activity_logs') AS tbl")
                tbl = cur.fetchone()
                if tbl and tbl.get("tbl"):
                    agent_id = self._ensure_public_agent(cur)
                    if agent_id is not None:
                        summary = f"[{engine_name}] {action}"
                        if target:
                            summary += f" -> {target}"
                        cur.execute(
                            """
                            INSERT INTO public.activity_logs (agent_id, action, details)
                            VALUES (%s, %s, %s)
                            """,
                            (
                                agent_id,
                                summary[:200],
                                json.dumps({"outcome": outcome, **(details or {})}),
                            ),
                        )

    def health_check(self) -> dict[str, Any]:
        """Verify PostgreSQL connectivity and report schema table counts."""
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version() AS version")
                ver = cur.fetchone()["version"]
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = %s
                    ORDER BY table_name
                    """,
                    (self.schema,),
                )
                tables = [r["table_name"] for r in cur.fetchall()]
                return {
                    "connected": True,
                    "version": ver,
                    "schema": self.schema,
                    "tables": tables,
                }
