"""7. Memory Engine — PostgreSQL long-term memory for MAX."""

from __future__ import annotations

import json
import re
from typing import Any

from openjarvis.max.db import MaxDatabase
from openjarvis.max.security import SecurityEngine


def _build_or_tsquery(query: str) -> str:
    """Convert a natural-language query into a safe PostgreSQL OR tsquery string."""
    tokens = [tok for tok in re.findall(r"[A-Za-z0-9_]+", query) if len(tok) >= 2]
    if not tokens:
        return ""
    unique = list(dict.fromkeys(tokens[:12]))
    return " | ".join(unique)


class MemoryEngine:
    """Persists and recalls MAX's facts, decisions, architecture, and dev history."""

    def __init__(self, db: MaxDatabase, security: SecurityEngine) -> None:
        self.db = db
        self.security = security

    def remember_fact(
        self,
        category: str,
        subject: str,
        content: str,
        *,
        trust_tier: str = "trusted",
        source_task_id: int | None = None,
        importance_score: float = 1.0,
        mirror_public: bool = False,
    ) -> int:
        """Store a durable memory fact in PostgreSQL (deduplicated)."""
        safe_content = self.security.sanitize_text(content)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.memory_facts
                        (category, subject, content, trust_tier, source_task_id, importance_score)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (category, subject, content)
                    DO UPDATE SET
                        trust_tier = EXCLUDED.trust_tier,
                        importance_score = GREATEST({self.db.schema}.memory_facts.importance_score, EXCLUDED.importance_score)
                    RETURNING id
                    """,
                    (
                        category,
                        subject,
                        safe_content,
                        trust_tier,
                        source_task_id,
                        importance_score,
                    ),
                )
                fact_id = int(cur.fetchone()["id"])
                if mirror_public:
                    self._mirror_public_memory(
                        cur, f"[{category}] {subject}: {safe_content}"
                    )
        return fact_id

    def _mirror_public_memory(self, cur: Any, content: str) -> None:
        cur.execute("SELECT to_regclass('public.memories') AS tbl")
        tbl = cur.fetchone()
        if not tbl or not tbl.get("tbl"):
            return
        agent_id = self.db._ensure_public_agent(cur)
        if agent_id is not None:
            cur.execute(
                "INSERT INTO public.memories (agent_id, content) VALUES (%s, %s)",
                (agent_id, content),
            )

    def log_conversation(self, speaker: str, message: str) -> None:
        """Persist a King <-> MAX conversation turn into public.conversations if present."""
        normalized = "King" if speaker.lower() in {"king", "user"} else "Agent"
        safe_msg = self.security.sanitize_text(message)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass('public.conversations') AS tbl")
                tbl = cur.fetchone()
                if not tbl or not tbl.get("tbl"):
                    return
                agent_id = self.db._ensure_public_agent(cur)
                if agent_id is not None:
                    cur.execute(
                        """
                        INSERT INTO public.conversations (agent_id, speaker, message)
                        VALUES (%s, %s, %s)
                        """,
                        (agent_id, normalized, safe_msg),
                    )

    def save_architecture_snapshot(
        self,
        summary: str,
        components: dict[str, Any],
        *,
        git_commit: str = "",
    ) -> int:
        """Save an architectural snapshot of AI Kingdom."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.architecture_snapshots
                        (summary, components_json, git_commit)
                    VALUES (%s, %s::jsonb, %s)
                    RETURNING id
                    """,
                    (
                        self.security.sanitize_text(summary),
                        json.dumps(components),
                        git_commit,
                    ),
                )
                return int(cur.fetchone()["id"])

    def record_decision(
        self,
        title: str,
        decision: str,
        *,
        context: str = "",
        consequences: str = "",
        approved_by_king: bool = False,
    ) -> int:
        """Record a technical decision in PostgreSQL."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.technical_decisions
                        (title, context, decision, consequences, approved_by_king)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (title, context, decision, consequences, approved_by_king),
                )
                return int(cur.fetchone()["id"])

    def record_error_solution(
        self,
        error_signature: str,
        error_message: str,
        *,
        file_path: str = "",
        root_cause: str = "",
        solution: str = "",
        verified: bool = False,
    ) -> int:
        """Upsert an error signature and its solution in PostgreSQL."""
        safe_msg = self.security.sanitize_text(error_message)
        safe_sol = self.security.sanitize_text(solution)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.errors_and_solutions
                        (error_signature, error_message, file_path, root_cause, solution, verified)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (error_signature)
                    DO UPDATE SET
                        times_seen = {self.db.schema}.errors_and_solutions.times_seen + 1,
                        error_message = EXCLUDED.error_message,
                        root_cause = COALESCE(NULLIF(EXCLUDED.root_cause, ''), {self.db.schema}.errors_and_solutions.root_cause),
                        solution = COALESCE(NULLIF(EXCLUDED.solution, ''), {self.db.schema}.errors_and_solutions.solution),
                        verified = {self.db.schema}.errors_and_solutions.verified OR EXCLUDED.verified,
                        updated_at = NOW()
                    RETURNING id
                    """,
                    (
                        error_signature,
                        safe_msg,
                        file_path,
                        root_cause,
                        safe_sol,
                        verified,
                    ),
                )
                return int(cur.fetchone()["id"])

    def find_known_solution(self, error_signature: str) -> dict[str, Any] | None:
        """Look up a previously recorded solution by error signature."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT * FROM {self.db.schema}.errors_and_solutions
                    WHERE error_signature = %s AND solution <> ''
                    LIMIT 1
                    """,
                    (error_signature,),
                )
                row = cur.fetchone()
                return dict(row) if row else None

    def record_episode(
        self,
        *,
        task_id: int | None,
        title: str,
        outcome: str,
        lesson_summary: str,
        files_changed: list[str] | None = None,
        importance_score: float = 1.2,
    ) -> int:
        """Persist an episodic task retrospective for long-term project recall."""
        safe_lesson = self.security.sanitize_text(lesson_summary)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.memory_episodes
                        (task_id, title, outcome, lesson_summary, files_changed_json, importance_score)
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s)
                    RETURNING id
                    """,
                    (
                        task_id,
                        title[:300],
                        outcome,
                        safe_lesson[:4000],
                        json.dumps(files_changed or []),
                        importance_score,
                    ),
                )
                return int(cur.fetchone()["id"])

    def search_episodes(self, query: str = "", *, limit: int = 6) -> list[dict[str, Any]]:
        """Retrieve relevant episodic retrospectives using PG full-text ranking or recency."""
        cleaned = query.strip()
        or_q = _build_or_tsquery(cleaned)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                if cleaned and or_q:
                    cur.execute(
                        f"""
                        SELECT id, task_id, title, outcome, lesson_summary,
                               files_changed_json, importance_score, created_at
                        FROM {self.db.schema}.memory_episodes
                        WHERE to_tsvector('english', title || ' ' || lesson_summary)
                              @@ to_tsquery('english', %s)
                           OR title ILIKE %s
                           OR lesson_summary ILIKE %s
                        ORDER BY (ts_rank(to_tsvector('english', title || ' ' || lesson_summary),
                                          to_tsquery('english', %s)) + importance_score) DESC,
                                 created_at DESC
                        LIMIT %s
                        """,
                        (or_q, f"%{cleaned}%", f"%{cleaned}%", or_q, limit),
                    )
                else:
                    cur.execute(
                        f"""
                        SELECT id, task_id, title, outcome, lesson_summary,
                               files_changed_json, importance_score, created_at
                        FROM {self.db.schema}.memory_episodes
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return [dict(r) for r in cur.fetchall()]

    def recall_context(self, query: str = "", *, limit: int = 8) -> dict[str, Any]:
        """Assemble ranked long-term project memory (FTS facts, episodes, decisions, arch, errors)."""
        cleaned = query.strip()
        or_q = _build_or_tsquery(cleaned)
        pattern = f"%{cleaned}%" if cleaned else "%"
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                if cleaned and or_q:
                    cur.execute(
                        f"""
                        SELECT id, category, subject, content, importance_score, created_at,
                               ts_rank(
                                   to_tsvector('english', category || ' ' || subject || ' ' || content),
                                   to_tsquery('english', %s)
                               ) AS fts_rank
                        FROM {self.db.schema}.memory_facts
                        WHERE trust_tier NOT IN ('untrusted', 'archived')
                          AND (
                              to_tsvector('english', category || ' ' || subject || ' ' || content)
                                  @@ to_tsquery('english', %s)
                              OR subject ILIKE %s
                              OR content ILIKE %s
                              OR category ILIKE %s
                          )
                        ORDER BY (ts_rank(to_tsvector('english', category || ' ' || subject || ' ' || content),
                                          to_tsquery('english', %s)) + importance_score) DESC,
                                 created_at DESC
                        LIMIT %s
                        """,
                        (or_q, or_q, pattern, pattern, pattern, or_q, limit),
                    )
                else:
                    cur.execute(
                        f"""
                        SELECT id, category, subject, content, importance_score, created_at
                        FROM {self.db.schema}.memory_facts
                        WHERE trust_tier NOT IN ('untrusted', 'archived')
                        ORDER BY importance_score DESC, created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                facts = [dict(r) for r in cur.fetchall()]
                fact_ids = [int(f["id"]) for f in facts if f.get("id") is not None]
                if fact_ids:
                    cur.execute(
                        f"""
                        UPDATE {self.db.schema}.memory_facts
                        SET access_count = access_count + 1,
                            last_accessed_at = NOW()
                        WHERE id = ANY(%s)
                        """,
                        (fact_ids,),
                    )

                cur.execute(
                    f"""
                    SELECT title, decision, approved_by_king, created_at
                    FROM {self.db.schema}.technical_decisions
                    ORDER BY created_at DESC
                    LIMIT 5
                    """
                )
                decisions = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    f"""
                    SELECT summary, components_json, git_commit, created_at
                    FROM {self.db.schema}.architecture_snapshots
                    ORDER BY created_at DESC
                    LIMIT 1
                    """
                )
                arch = cur.fetchone()

                cur.execute(
                    f"""
                    SELECT error_signature, root_cause, solution, verified
                    FROM {self.db.schema}.errors_and_solutions
                    WHERE solution <> ''
                    ORDER BY verified DESC, updated_at DESC
                    LIMIT 5
                    """
                )
                solutions = [dict(r) for r in cur.fetchall()]

        episodes: list[dict[str, Any]] = []
        try:
            episodes = self.search_episodes(cleaned, limit=min(5, limit))
        except Exception:
            episodes = []

        return {
            "facts": facts,
            "episodes": episodes,
            "decisions": decisions,
            "architecture": dict(arch) if arch else None,
            "error_solutions": solutions,
        }
