"""
UniMemory Tier 2: Episodic Memory & Failure Reflections (Law-STARK)
===================================================================
Enforces the Tony Stark gold-titanium philosophy: record every crash,
distill the atmospheric icing countermeasure, and block repeat failures.
"""

import hashlib
import json
import re
import sqlite3
from datetime import UTC, datetime
from typing import Any

from unimemory.db import db_transaction, get_db_connection, upsert_fts_entry
from unimemory.exceptions import RetrievalError
from unimemory.models import EpisodeStatus, EpisodicEntry


class EpisodicMemoryManager:

    def __init__(self, db_conn: sqlite3.Connection | None = None):
        self._conn = db_conn

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return get_db_connection()

    @staticmethod
    def compute_failure_signature(project: str, goal: str, errors_encountered: list[str]) -> str:
        err_head = errors_encountered[0].strip().lower()[:120] if errors_encountered else "none"
        raw = f"{project.strip().lower()}|{goal.strip().lower()}|{err_head}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def record_episode(
        self,
        project: str,
        goal: str,
        steps_taken: list[str],
        errors_encountered: list[str],
        root_cause_lesson: str,
        status: str = "SUCCESS",
        episode_id: str | None = None
    ) -> EpisodicEntry:
        """Records an episodic execution trace into the ledger with validated status & recurrence signature."""
        status_enum = EpisodeStatus(status.strip().upper())
        eff_status = status_enum.value

        conn = self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        if not episode_id:
            raw_hash = f"{project}:{goal}:{now_str}"
            episode_id = f"ep_{hashlib.sha256(raw_hash.encode()).hexdigest()[:12]}"

        steps_json = json.dumps(steps_taken)
        errors_json = json.dumps(errors_encountered)
        failure_sig = (
            self.compute_failure_signature(project, goal, errors_encountered)
            if eff_status in ("FAILED", "PARTIAL", "BLOCKED")
            else None
        )

        with db_transaction(conn):
            conn.execute(
                """
                INSERT OR REPLACE INTO episodic_ledger (
                    episode_id, project, goal, steps_json, errors_json, root_cause_lesson,
                    status, failure_signature, effectiveness_score, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?)
                """,
                (
                    episode_id,
                    project,
                    goal,
                    steps_json,
                    errors_json,
                    root_cause_lesson,
                    eff_status,
                    failure_sig,
                    now_str,
                ),
            )

            content_text = f"Goal: {goal} | Status: {eff_status} | Lesson: {root_cause_lesson} | Errors: {' '.join(errors_encountered)}"
            upsert_fts_entry(
                conn,
                doc_id=episode_id,
                tier_name="episodic",
                entity_key=goal,
                content_text=content_text,
                project=project,
            )

        return EpisodicEntry(
            episode_id=episode_id,
            project=project,
            goal=goal,
            steps_taken=steps_taken,
            errors_encountered=errors_encountered,
            root_cause_lesson=root_cause_lesson,
            status=eff_status,
            failure_signature=failure_sig,
            effectiveness_score=0.0,
            created_at=now_str,
        )

    def get_recurrence_clusters(
        self,
        project: str | None = None,
        min_count: int = 2,
    ) -> list[dict[str, Any]]:
        """Groups recurring failed/partial episodes by deterministic failure_signature."""
        conn = self._get_conn()
        clauses = ["failure_signature IS NOT NULL", "status IN ('FAILED', 'PARTIAL', 'BLOCKED')"]
        params: list[Any] = []
        if project:
            clauses.append("project = ?")
            params.append(project)
        params.append(min_count)
        rows = conn.execute(
            f"""
            SELECT failure_signature, project, COUNT(*) AS occurrence_count,
                   MAX(goal) AS sample_goal, MAX(root_cause_lesson) AS latest_lesson
            FROM episodic_ledger
            WHERE {' AND '.join(clauses)}
            GROUP BY failure_signature, project
            HAVING COUNT(*) >= ?
            ORDER BY occurrence_count DESC, failure_signature ASC
            """,
            params,
        ).fetchall()
        return [
            {
                "failure_signature": r["failure_signature"],
                "project": r["project"],
                "occurrence_count": int(r["occurrence_count"]),
                "sample_goal": r["sample_goal"],
                "latest_lesson": r["latest_lesson"],
            }
            for r in rows
        ]

    def record_countermeasure_outcome(self, episode_id: str, effective: bool) -> float:
        """Tracks whether a recorded countermeasure prevented recurrence (+1.0 / -0.5)."""
        conn = self._get_conn()
        delta = 1.0 if effective else -0.5
        with db_transaction(conn):
            conn.execute(
                "UPDATE episodic_ledger SET effectiveness_score = effectiveness_score + ? WHERE episode_id = ?",
                (delta, episode_id),
            )
            row = conn.execute(
                "SELECT effectiveness_score FROM episodic_ledger WHERE episode_id = ?",
                (episode_id,),
            ).fetchone()
            return float(row["effectiveness_score"]) if row else 0.0

    def get_stark_countermeasures(self, task_or_goal: str, project: str | None = None, limit: int = 3) -> list[EpisodicEntry]:
        """
        Retrieves relevant past failure lessons and countermeasures for the given task.
        Prevents repeating identical mistakes across turns or sessions.
        """
        conn = self._get_conn()
        cur = conn.cursor()

        clean_tokens = [t for t in re.findall(r"[A-Za-z0-9_]+", task_or_goal) if len(t) > 2][:4]
        if not clean_tokens:
            return []

        fts_query = " OR ".join(f'"{t}"*' for t in clean_tokens)

        sql = """
            SELECT doc_id FROM memory_fts
            WHERE tier_name = 'episodic' AND memory_fts MATCH ?
        """
        params: list[Any] = [fts_query]
        if project:
            sql += " AND project = ?"
            params.append(project)

        sql += " LIMIT 15;"

        try:
            cur.execute(sql, params)
            doc_ids = [r["doc_id"] for r in cur.fetchall()]
        except sqlite3.Error as exc:
            raise RetrievalError(f"Episodic FTS5 query failed: {exc}") from exc

        if not doc_ids:
            return []

        placeholders = ",".join("?" for _ in doc_ids)
        cur.execute(f"""
            SELECT episode_id, project, goal, steps_json, errors_json, root_cause_lesson, status, created_at
            FROM episodic_ledger
            WHERE episode_id IN ({placeholders})
            ORDER BY CASE WHEN status != 'SUCCESS' THEN 0 ELSE 1 END, created_at DESC
            LIMIT ?
        """, (*doc_ids, limit))

        rows = cur.fetchall()
        entries = []
        for r in rows:
            entries.append(EpisodicEntry(
                episode_id=r["episode_id"],
                project=r["project"],
                goal=r["goal"],
                steps_taken=json.loads(r["steps_json"]),
                errors_encountered=json.loads(r["errors_json"]),
                root_cause_lesson=r["root_cause_lesson"],
                status=r["status"],
                created_at=str(r["created_at"])
            ))

        return entries

    def list_recent(self, project: str | None = None, limit: int = 10) -> list[EpisodicEntry]:
        """Lists recent episodic execution logs."""
        conn = self._get_conn()
        cur = conn.cursor()

        if project:
            cur.execute("""
                SELECT episode_id, project, goal, steps_json, errors_json, root_cause_lesson, status, created_at
                FROM episodic_ledger
                WHERE project = ?
                ORDER BY created_at DESC LIMIT ?
            """, (project, limit))
        else:
            cur.execute("""
                SELECT episode_id, project, goal, steps_json, errors_json, root_cause_lesson, status, created_at
                FROM episodic_ledger
                ORDER BY created_at DESC LIMIT ?
            """, (limit,))

        return [
            EpisodicEntry(
                episode_id=r["episode_id"],
                project=r["project"],
                goal=r["goal"],
                steps_taken=json.loads(r["steps_json"]),
                errors_encountered=json.loads(r["errors_json"]),
                root_cause_lesson=r["root_cause_lesson"],
                status=r["status"],
                created_at=str(r["created_at"])
            )
            for r in cur.fetchall()
        ]
