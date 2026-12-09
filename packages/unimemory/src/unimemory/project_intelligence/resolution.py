"""
Project-Scoped Deterministic Entity Resolution & Alias Candidates (`UM-PIE` Phase 2).

Rules:
1. Exact canonical_name match (case-insensitive) within `project_scope`.
2. Declared alias in `entity_aliases` mapped to an active `project_knowledge` entity.
3. Normalized token match -> resolves ONLY if unique; multiple matches or fuzzy
   similarity >= 0.72 are recorded in `entity_resolution_candidates` (`PENDING`)
   and NEVER auto-merged.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import UTC, datetime
from difflib import SequenceMatcher
from typing import Any

_NORM_RE = re.compile(r"[^a-z0-9]+")


def _normalize_token(text: str) -> str:
    return _NORM_RE.sub("", text.strip().lower())


class EntityResolver:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def resolve_entity_name(
        self,
        project_scope: str,
        name: str,
        *,
        fuzzy_threshold: float = 0.72,
    ) -> dict[str, Any]:
        cleaned = name.strip()
        if not cleaned:
            return {"resolved": None, "match_type": "EMPTY", "ambiguous": False, "candidates": []}

        # 1. Exact case-insensitive canonical_name match
        exact = self.conn.execute(
            """
            SELECT knowledge_id, canonical_name, entity_type FROM project_knowledge
            WHERE project_scope = ? AND lower(canonical_name) = lower(?) AND is_current = 1
            ORDER BY revision DESC LIMIT 1
            """,
            (project_scope, cleaned),
        ).fetchone()
        if exact:
            return {
                "resolved": dict(exact),
                "match_type": "EXACT",
                "ambiguous": False,
                "candidates": [],
            }

        # 2. Declared alias match within this project's DB
        alias_row = self.conn.execute(
            "SELECT canonical_entity FROM entity_aliases WHERE lower(alias) = lower(?) LIMIT 1",
            (cleaned,),
        ).fetchone()
        if alias_row:
            aliased = self.conn.execute(
                """
                SELECT knowledge_id, canonical_name, entity_type FROM project_knowledge
                WHERE project_scope = ? AND lower(canonical_name) = lower(?) AND is_current = 1
                ORDER BY revision DESC LIMIT 1
                """,
                (project_scope, alias_row["canonical_entity"]),
            ).fetchone()
            if aliased:
                return {
                    "resolved": dict(aliased),
                    "match_type": "ALIAS",
                    "ambiguous": False,
                    "candidates": [],
                }

        # 3. Normalized token + fuzzy candidate detection (never auto-merge ambiguous)
        norm_query = _normalize_token(cleaned)
        all_current = self.conn.execute(
            """
            SELECT knowledge_id, canonical_name, entity_type FROM project_knowledge
            WHERE project_scope = ? AND is_current = 1
            ORDER BY canonical_name ASC
            """,
            (project_scope,),
        ).fetchall()

        norm_matches = [dict(r) for r in all_current if _normalize_token(r["canonical_name"]) == norm_query and norm_query]
        if len(norm_matches) == 1:
            return {
                "resolved": norm_matches[0],
                "match_type": "NORMALIZED_UNIQUE",
                "ambiguous": False,
                "candidates": [],
            }

        candidates: list[dict[str, Any]] = []
        now = datetime.now(UTC).isoformat()

        if len(norm_matches) > 1:
            for r in norm_matches:
                candidates.append(self._upsert_candidate(project_scope, cleaned, r, "AMBIGUOUS_NORMALIZED", 0.95, now))
            return {"resolved": None, "match_type": "AMBIGUOUS", "ambiguous": True, "candidates": candidates}

        for r in all_current:
            score = SequenceMatcher(None, cleaned.lower(), r["canonical_name"].lower()).ratio()
            if score >= fuzzy_threshold:
                candidates.append(self._upsert_candidate(project_scope, cleaned, dict(r), "FUZZY_SIMILARITY", round(score, 4), now))

        if candidates:
            self.conn.commit()
            return {"resolved": None, "match_type": "CANDIDATE_ONLY", "ambiguous": True, "candidates": candidates}

        return {"resolved": None, "match_type": "UNRESOLVED", "ambiguous": False, "candidates": []}

    def _upsert_candidate(
        self,
        project_scope: str,
        source_name: str,
        target: dict[str, Any],
        reason: str,
        score: float,
        now: str,
    ) -> dict[str, Any]:
        raw_cid = f"{project_scope}:{source_name.lower()}:{target['knowledge_id']}"
        cid = f"erc-{hashlib.sha256(raw_cid.encode()).hexdigest()[:16]}"
        self.conn.execute(
            """
            INSERT INTO entity_resolution_candidates (
                candidate_id, project_scope, source_name, target_knowledge_id,
                target_canonical_name, match_reason, similarity_score, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
            ON CONFLICT(project_scope, source_name, target_knowledge_id) DO UPDATE SET
                match_reason = excluded.match_reason,
                similarity_score = excluded.similarity_score
            """,
            (cid, project_scope, source_name, target["knowledge_id"], target["canonical_name"], reason, score, now),
        )
        return {
            "candidate_id": cid,
            "project_scope": project_scope,
            "source_name": source_name,
            "target_knowledge_id": target["knowledge_id"],
            "target_canonical_name": target["canonical_name"],
            "match_reason": reason,
            "similarity_score": score,
            "status": "PENDING",
        }

    def list_candidates(self, project_scope: str, status: str = "PENDING") -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT * FROM entity_resolution_candidates
            WHERE project_scope = ? AND status = ?
            ORDER BY similarity_score DESC, created_at ASC
            """,
            (project_scope, status),
        ).fetchall()
        return [dict(r) for r in rows]

    def accept_candidate(self, candidate_id: str) -> dict[str, Any]:
        row = self.conn.execute(
            "SELECT * FROM entity_resolution_candidates WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        if not row:
            raise KeyError(f"Candidate '{candidate_id}' not found.")
        now = datetime.now(UTC).isoformat()
        self.conn.execute(
            "UPDATE entity_resolution_candidates SET status = 'ACCEPTED', resolved_at = ? WHERE candidate_id = ?",
            (now, candidate_id),
        )
        self.conn.execute(
            "INSERT OR REPLACE INTO entity_aliases (alias, canonical_entity) VALUES (?, ?)",
            (row["source_name"], row["target_canonical_name"]),
        )
        self.conn.commit()
        updated = self.conn.execute(
            "SELECT * FROM entity_resolution_candidates WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        return dict(updated)

    def reject_candidate(self, candidate_id: str) -> dict[str, Any]:
        row = self.conn.execute(
            "SELECT * FROM entity_resolution_candidates WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        if not row:
            raise KeyError(f"Candidate '{candidate_id}' not found.")
        now = datetime.now(UTC).isoformat()
        self.conn.execute(
            "UPDATE entity_resolution_candidates SET status = 'REJECTED', resolved_at = ? WHERE candidate_id = ?",
            (now, candidate_id),
        )
        self.conn.execute(
            "DELETE FROM entity_aliases WHERE lower(alias) = lower(?) AND lower(canonical_entity) = lower(?)",
            (row["source_name"], row["target_canonical_name"]),
        )
        self.conn.commit()
        updated = self.conn.execute(
            "SELECT * FROM entity_resolution_candidates WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        return dict(updated)
