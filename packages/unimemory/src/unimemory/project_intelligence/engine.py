"""
UniMemory Project Intelligence Engine (`ProjectIntelligenceEngine`).

Provides:
- `sync_project_knowledge(project_path, project_scope)`
- Root confinement & symlink-escape denial
- Crash-safe SQLite transactions + `project_processing_runs` tracking
- Deleted source cleanup (retires FTS entries)
- Project state, conflict inspection/resolution, provenance, history, and diagnostics
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import db_transaction, delete_fts_entry, get_db_connection
from unimemory.models import ProjectKnowledgeItem
from unimemory.project_intelligence.authority import classify_source_category
from unimemory.project_intelligence.extractor import (
    extract_from_json,
    extract_from_markdown,
    extract_from_source_code,
    parse_frontmatter,
)
from unimemory.project_intelligence.reconciler import KnowledgeReconciler
from unimemory.project_intelligence.resolution import EntityResolver
from unimemory.project_intelligence.unigov_adapter import UniGovReadOnlyAdapter

SUPPORTED_EXTENSIONS = {".md", ".txt", ".json", ".py", ".kt", ".kts", ".rs", ".ts", ".tsx", ".js", ".sql"}
IGNORED_DIRS = {
    ".git", ".next", ".gradle", ".kotlin", ".uniforge",
    "__pycache__", ".pytest_cache", "node_modules", "build", "dist", ".venv", ".unigov",
    "backups_live_device", "backups_pixel7a_nov",
}
MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_CHUNK_CHARS = 250_000


def _chunk_large_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split oversized documents cleanly on Markdown heading or newline boundaries."""
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            split_at = text.rfind("\n## ", start, end)
            if split_at <= start:
                split_at = text.rfind("\n", start, end)
            if split_at > start:
                end = split_at + 1
        chunks.append(text[start:end])
        start = end
    return chunks


def _source_id(project_scope: str, rel_path: str) -> str:
    return f"src-{hashlib.sha256(f'{project_scope}|{rel_path}'.encode('utf-8')).hexdigest()[:16]}"


class ProjectIntelligenceEngine:
    """Orchestrates deterministic project understanding, reconciliation, and state queries."""

    def __init__(self, db_conn: sqlite3.Connection | None = None):
        self._conn = db_conn

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return get_db_connection()

    def sync_project_knowledge(
        self,
        project_path: Path | str,
        project_scope: str = "GLOBAL",
        *,
        fail_at_stage: str | None = None,
        target_files: list[str] | tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        """
        Incrementally synchronize project documents and code into UniMemory:
        Discover -> Validate -> Read -> Hash -> Parse -> Extract -> Reconcile -> Persist -> Index -> Verify.
        """
        start_t = time.perf_counter()
        root = Path(project_path).resolve()
        if not root.is_dir():
            raise ValueError(f"Project root does not exist or is not a directory: {project_path}")

        conn = self._get_conn()
        reconciler = KnowledgeReconciler(conn)
        run_id = f"run-{uuid.uuid4().hex[:12]}"
        now = datetime.now(UTC).isoformat()

        with db_transaction(conn, immediate=True):
            conn.execute(
                """
                INSERT INTO project_processing_runs (run_id, project_scope, project_root, status, started_at)
                VALUES (?, ?, ?, 'RUNNING', ?)
                """,
                (run_id, project_scope, str(root), now),
            )

        discovered = 0
        changed = 0
        extracted_total = 0
        conflicts_total = 0
        errors_total = 0
        skipped_unchanged = 0
        deleted_count = 0
        seen_rel_paths: set[str] = set()
        warnings: list[str] = []

        try:
            with db_transaction(conn, immediate=True):
                candidate_paths: list[Path] = []
                missing_target_rel_paths: set[str] = set()
                if target_files is not None:
                    for raw_rel in sorted({p.replace("\\", "/").lstrip("./") for p in target_files if p}):
                        if any(part in IGNORED_DIRS for part in Path(raw_rel).parts):
                            continue
                        fpath = root / raw_rel
                        if not fpath.exists() and not fpath.is_symlink():
                            missing_target_rel_paths.add(raw_rel)
                        else:
                            candidate_paths.append(fpath)
                else:
                    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
                        dirnames[:] = sorted(
                            d for d in dirnames if d not in IGNORED_DIRS and not (Path(dirpath) / d).is_symlink()
                        )
                        for fname in sorted(filenames):
                            candidate_paths.append(Path(dirpath) / fname)

                for fpath in candidate_paths:
                    fname = fpath.name
                    rel_path = fpath.relative_to(root).as_posix()

                    # Security: Reject symlinks escaping project root
                    if fpath.is_symlink():
                        try:
                            resolved = fpath.resolve(strict=True)
                            if root not in resolved.parents and resolved != root:
                                errors_total += 1
                                warnings.append(f"SYMLINK_ESCAPE_DENIED: {rel_path}")
                                continue
                        except OSError:
                            errors_total += 1
                            warnings.append(f"BROKEN_SYMLINK: {rel_path}")
                            continue

                    if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                        continue
                    if fpath.suffix.lower() == ".json" and fname.startswith("real") and "data" in fpath.parts:
                        continue

                    discovered += 1
                    seen_rel_paths.add(rel_path)

                    try:
                        raw_bytes = fpath.read_bytes()
                        text = raw_bytes.decode("utf-8")
                    except (OSError, UnicodeDecodeError) as exc:
                        errors_total += 1
                        warnings.append(f"READ_ERROR ({rel_path}): {exc}")
                        continue

                    content_hash = hashlib.sha256(raw_bytes).hexdigest()
                    sid = _source_id(project_scope, rel_path)
                    existing_src = conn.execute(
                        "SELECT content_hash, deleted_at FROM project_sources WHERE source_id = ?",
                        (sid,),
                    ).fetchone()

                    if existing_src and existing_src["content_hash"] == content_hash and existing_src["deleted_at"] is None:
                        conn.execute(
                            "UPDATE project_sources SET last_seen_at = ? WHERE source_id = ?",
                            (now, sid),
                        )
                        skipped_unchanged += 1
                        continue

                    changed += 1
                    fm, body = parse_frontmatter(text) if rel_path.lower().endswith(".md") else ({}, text)
                    source_cat = classify_source_category(rel_path, fm)
                    src_version = str(fm.get("version", "1.0"))

                    conn.execute(
                        """
                        INSERT INTO project_sources (
                            source_id, project_scope, source_type, relative_path, content_hash,
                            source_version, authority_level, parser_version, status, error_message,
                            first_seen_at, last_seen_at, last_processed_at, deleted_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, '1.0.0', 'ACTIVE', '', ?, ?, ?, NULL)
                        ON CONFLICT(source_id) DO UPDATE SET
                            source_type = excluded.source_type,
                            content_hash = excluded.content_hash,
                            source_version = excluded.source_version,
                            authority_level = excluded.authority_level,
                            parser_version = excluded.parser_version,
                            status = 'ACTIVE',
                            error_message = '',
                            last_seen_at = excluded.last_seen_at,
                            last_processed_at = excluded.last_processed_at,
                            deleted_at = NULL
                        """,
                        (sid, project_scope, source_cat, rel_path, content_hash, src_version, source_cat, now, now, now),
                    )

                    prev_ver_row = conn.execute(
                        """
                        SELECT version_id FROM project_source_versions
                        WHERE source_id = ?
                        ORDER BY created_at DESC, rowid DESC
                        LIMIT 1
                        """,
                        (sid,),
                    ).fetchone()
                    supersedes_vid = prev_ver_row["version_id"] if prev_ver_row else None
                    ver_id = f"ver-{hashlib.sha256(f'{sid}:{content_hash}:{now}'.encode()).hexdigest()[:16]}"
                    conn.execute(
                        """
                        INSERT INTO project_source_versions (
                            version_id, source_id, project_scope, relative_path, content_hash,
                            source_version, authority_level, parser_version, supersedes_version_id, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, '1.0.0', ?, ?)
                        """,
                        (ver_id, sid, project_scope, rel_path, content_hash, src_version, source_cat, supersedes_vid, now),
                    )

                    if fail_at_stage == "after_source_registration":
                        raise RuntimeError("Injected failure after_source_registration")

                    # Parse & extract (auto-chunk oversized text/spec files)
                    try:
                        if rel_path.lower().endswith((".md", ".txt")):
                            items, rels = [], []
                            for chunk in _chunk_large_text(body):
                                c_items, c_rels = extract_from_markdown(
                                    relative_path=rel_path,
                                    text=chunk,
                                    frontmatter=fm,
                                    source_category=source_cat,
                                )
                                items.extend(c_items)
                                rels.extend(c_rels)
                        elif rel_path.lower().endswith(".json"):
                            items, rels = extract_from_json(
                                relative_path=rel_path,
                                text=text,
                                source_category=source_cat,
                            )
                        else:
                            items, rels = [], []
                            for chunk in _chunk_large_text(text):
                                c_items, c_rels = extract_from_source_code(
                                    relative_path=rel_path,
                                    text=chunk,
                                )
                                items.extend(c_items)
                                rels.extend(c_rels)
                    except Exception as exc:
                        errors_total += 1
                        conn.execute(
                            "UPDATE project_sources SET status = 'ERROR', error_message = ? WHERE source_id = ?",
                            (str(exc)[:300], sid),
                        )
                        warnings.append(f"PARSE_ERROR ({rel_path}): {exc}")
                        continue

                    if fail_at_stage == "after_parse":
                        raise RuntimeError("Injected failure after_parse")

                    rec = reconciler.reconcile_source_knowledge(
                        project_scope=project_scope,
                        source_id=sid,
                        source_category=source_cat,
                        frontmatter=fm,
                        items=items,
                        relations=rels,
                        now_iso=now,
                    )
                    extracted_total += rec["extracted_count"]
                    conflicts_total += rec["conflict_count"]
                    warnings.extend(rec["authority_warnings"])

                    if fail_at_stage == "before_run_complete":
                        raise RuntimeError("Injected failure before_run_complete")

                # Handle deleted sources (retire current knowledge + clean FTS5)
                if target_files is not None:
                    active_sources = (
                        conn.execute(
                            f"SELECT source_id, relative_path FROM project_sources WHERE project_scope = ? AND deleted_at IS NULL AND relative_path IN ({','.join('?' for _ in missing_target_rel_paths)})",
                            (project_scope, *sorted(missing_target_rel_paths)),
                        ).fetchall()
                        if missing_target_rel_paths
                        else []
                    )
                else:
                    active_sources = conn.execute(
                        "SELECT source_id, relative_path FROM project_sources WHERE project_scope = ? AND deleted_at IS NULL",
                        (project_scope,),
                    ).fetchall()
                for srow in active_sources:
                    if target_files is not None or srow["relative_path"] not in seen_rel_paths:
                        deleted_count += 1
                        conn.execute(
                            "UPDATE project_sources SET status = 'DELETED', deleted_at = ? WHERE source_id = ?",
                            (now, srow["source_id"]),
                        )
                        pk_rows = conn.execute(
                            "SELECT knowledge_id FROM project_knowledge WHERE project_scope = ? AND source_id = ? AND is_current = 1",
                            (project_scope, srow["source_id"]),
                        ).fetchall()
                        for pk in pk_rows:
                            conn.execute(
                                "UPDATE project_knowledge SET is_current = 0, valid_to = ?, tx_to = ? WHERE knowledge_id = ?",
                                (now, now, pk["knowledge_id"]),
                            )
                            delete_fts_entry(conn, doc_id=pk["knowledge_id"], tier_name="project_knowledge")

                conn.execute(
                    """
                    UPDATE project_processing_runs
                    SET status = 'COMPLETED', discovered_count = ?, changed_count = ?,
                        extracted_count = ?, conflict_count = ?, error_count = ?, completed_at = ?
                    WHERE run_id = ?
                    """,
                    (discovered, changed, extracted_total, conflicts_total, errors_total, datetime.now(UTC).isoformat(), run_id),
                )
        except Exception as exc:
            with db_transaction(conn, immediate=True):
                conn.execute(
                    "UPDATE project_processing_runs SET status = 'FAILED', error_message = ?, completed_at = ? WHERE run_id = ?",
                    (str(exc)[:300], datetime.now(UTC).isoformat(), run_id),
                )
            raise

        duration_ms = round((time.perf_counter() - start_t) * 1000.0, 2)
        return {
            "run_id": run_id,
            "project_scope": project_scope,
            "project_root": str(root),
            "discovered": discovered,
            "changed": changed,
            "skipped_unchanged": skipped_unchanged,
            "deleted": deleted_count,
            "extracted": extracted_total,
            "conflicts": conflicts_total,
            "errors": errors_total,
            "warnings": warnings,
            "duration_ms": duration_ms,
        }

    @staticmethod
    def _row_to_item(r: sqlite3.Row) -> ProjectKnowledgeItem:
        return ProjectKnowledgeItem(
            knowledge_id=r["knowledge_id"],
            project_scope=r["project_scope"],
            entity_type=r["entity_type"],
            canonical_name=r["canonical_name"],
            description=r["description"],
            source_id=r["source_id"],
            source_section=r["source_section"],
            extraction_method=r["extraction_method"],
            confidence=float(r["confidence"]),
            plan_status=r["plan_status"],
            implementation_status=r["implementation_status"],
            verification_status=r["verification_status"],
            deployment_status=r["deployment_status"],
            revision=int(r["revision"]),
            superseded_by=r["superseded_by"],
            is_current=bool(r["is_current"]),
            valid_from=str(r["valid_from"]),
            valid_to=r["valid_to"],
            tx_from=str(r["tx_from"]),
            tx_to=r["tx_to"],
        )

    def get_project_state(self, project_scope: str = "GLOBAL") -> list[ProjectKnowledgeItem]:
        conn = self._get_conn()
        rows = conn.execute(
            """
            SELECT * FROM project_knowledge
            WHERE project_scope = ? AND is_current = 1
            ORDER BY entity_type ASC, canonical_name ASC
            """,
            (project_scope,),
        ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def query_state_at(
        self,
        project_scope: str = "GLOBAL",
        valid_at: str | None = None,
        tx_at: str | None = None,
    ) -> list[ProjectKnowledgeItem]:
        """Reconstruct bitemporal project knowledge state at optional valid_at / tx_at timestamps."""
        conn = self._get_conn()
        clauses = ["project_scope = ?"]
        params: list[Any] = [project_scope]

        if valid_at is not None:
            clauses.append("valid_from <= ?")
            clauses.append("(valid_to IS NULL OR valid_to > ?)")
            params.extend([valid_at, valid_at])

        if tx_at is not None:
            clauses.append("tx_from <= ?")
            clauses.append("(tx_to IS NULL OR tx_to > ?)")
            params.extend([tx_at, tx_at])

        if valid_at is None and tx_at is None:
            clauses.append("is_current = 1")

        where_sql = " AND ".join(clauses)
        rows = conn.execute(
            f"""
            SELECT * FROM project_knowledge
            WHERE {where_sql}
            ORDER BY entity_type ASC, canonical_name ASC, revision ASC
            """,
            tuple(params),
        ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def get_document_versions(
        self,
        project_scope: str = "GLOBAL",
        relative_path: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return immutable document version history for a project (or specific path)."""
        conn = self._get_conn()
        if relative_path is not None:
            rows = conn.execute(
                """
                SELECT * FROM project_source_versions
                WHERE project_scope = ? AND relative_path = ?
                ORDER BY created_at ASC, rowid ASC
                """,
                (project_scope, relative_path),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM project_source_versions
                WHERE project_scope = ?
                ORDER BY relative_path ASC, created_at ASC, rowid ASC
                """,
                (project_scope,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_history(self, project_scope: str, canonical_name: str) -> list[ProjectKnowledgeItem]:
        conn = self._get_conn()
        rows = conn.execute(
            """
            SELECT * FROM project_knowledge
            WHERE project_scope = ? AND lower(canonical_name) = lower(?)
            ORDER BY revision ASC, valid_from ASC, tx_from ASC
            """,
            (project_scope, canonical_name),
        ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def list_conflicts(self, project_scope: str = "GLOBAL", status: str = "OPEN") -> list[dict[str, Any]]:
        conn = self._get_conn()
        rows = conn.execute(
            """
            SELECT * FROM project_conflicts
            WHERE project_scope = ? AND status = ?
            ORDER BY created_at DESC
            """,
            (project_scope, status),
        ).fetchall()
        return [dict(r) for r in rows]

    def resolve_conflict(self, conflict_id: str, resolved_by: str, resolution_note: str) -> dict[str, Any]:
        conn = self._get_conn()
        now = datetime.now(UTC).isoformat()
        with db_transaction(conn, immediate=True):
            row = conn.execute("SELECT * FROM project_conflicts WHERE conflict_id = ?", (conflict_id,)).fetchone()
            if not row:
                raise ValueError(f"Conflict '{conflict_id}' not found.")
            conn.execute(
                """
                UPDATE project_conflicts
                SET status = 'RESOLVED', resolved_by = ?, resolution_note = ?, resolved_at = ?
                WHERE conflict_id = ?
                """,
                (resolved_by, resolution_note, now, conflict_id),
            )
        return dict(conn.execute("SELECT * FROM project_conflicts WHERE conflict_id = ?", (conflict_id,)).fetchone())

    def get_provenance(self, knowledge_id: str) -> dict[str, Any] | None:
        conn = self._get_conn()
        row = conn.execute(
            """
            SELECT pk.*, ps.relative_path, ps.source_type, ps.content_hash, ps.source_version
            FROM project_knowledge pk
            JOIN project_sources ps ON pk.source_id = ps.source_id
            WHERE pk.knowledge_id = ?
            """,
            (knowledge_id,),
        ).fetchone()
        return dict(row) if row else None

    def recover_incomplete_runs(self, project_scope: str | None = None) -> int:
        """Mark interrupted RUNNING runs as FAILED so startup state is clean and auditable."""
        conn = self._get_conn()
        now = datetime.now(UTC).isoformat()
        with db_transaction(conn, immediate=True):
            if project_scope:
                cur = conn.execute(
                    "UPDATE project_processing_runs SET status = 'FAILED', error_message = 'Recovered after interrupted run', completed_at = ? WHERE project_scope = ? AND status = 'RUNNING'",
                    (now, project_scope),
                )
            else:
                cur = conn.execute(
                    "UPDATE project_processing_runs SET status = 'FAILED', error_message = 'Recovered after interrupted run', completed_at = ? WHERE status = 'RUNNING'",
                    (now,),
                )
            return cur.rowcount

    def diagnostics(self, project_scope: str | None = None) -> dict[str, Any]:
        conn = self._get_conn()
        scope_clause = " WHERE project_scope = ?" if project_scope else ""
        params = (project_scope,) if project_scope else ()
        src_cnt = conn.execute(f"SELECT count(*) FROM project_sources{scope_clause}", params).fetchone()[0]
        err_cnt = conn.execute(
            "SELECT count(*) FROM project_sources WHERE status = 'ERROR'" + (" AND project_scope = ?" if project_scope else ""),
            params,
        ).fetchone()[0]
        pk_cnt = conn.execute(
            "SELECT count(*) FROM project_knowledge WHERE is_current = 1" + (" AND project_scope = ?" if project_scope else ""),
            params,
        ).fetchone()[0]
        open_conf = conn.execute(
            "SELECT count(*) FROM project_conflicts WHERE status = 'OPEN'" + (" AND project_scope = ?" if project_scope else ""),
            params,
        ).fetchone()[0]
        running_runs = conn.execute(
            "SELECT count(*) FROM project_processing_runs WHERE status = 'RUNNING'" + (" AND project_scope = ?" if project_scope else ""),
            params,
        ).fetchone()[0]
        return {
            "sources_registered": int(src_cnt),
            "source_errors": int(err_cnt),
            "current_knowledge_items": int(pk_cnt),
            "open_conflicts": int(open_conf),
            "interrupted_runs": int(running_runs),
        }

    def resolve_entity_name(self, project_scope: str, name: str, *, fuzzy_threshold: float = 0.72) -> dict[str, Any]:
        return EntityResolver(self._get_conn()).resolve_entity_name(
            project_scope=project_scope,
            name=name,
            fuzzy_threshold=fuzzy_threshold,
        )

    def list_entity_candidates(self, project_scope: str, status: str = "PENDING") -> list[dict[str, Any]]:
        return EntityResolver(self._get_conn()).list_candidates(project_scope=project_scope, status=status)

    def accept_entity_candidate(self, candidate_id: str) -> dict[str, Any]:
        return EntityResolver(self._get_conn()).accept_candidate(candidate_id)

    def reject_entity_candidate(self, candidate_id: str) -> dict[str, Any]:
        return EntityResolver(self._get_conn()).reject_candidate(candidate_id)

    def sync_unigov_plan(self, project_root: Path | str, project_scope: str = "GLOBAL") -> dict[str, Any]:
        return UniGovReadOnlyAdapter().sync_into_project_intelligence(
            intelligence_conn=self._get_conn(),
            project_root=project_root,
            project_scope=project_scope,
        )

    def stage_knowledge_proposal(
        self,
        *,
        project_scope: str,
        project_root: Path | str,
        relative_path: str,
        actor_id: str = "um-pie-agent",
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
    ) -> dict[str, Any]:
        from unimemory.project_intelligence.proposals import KnowledgeProposalManager

        return KnowledgeProposalManager(self._get_conn()).stage_document_proposal(
            project_scope=project_scope,
            project_root=project_root,
            relative_path=relative_path,
            actor_id=actor_id,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
        )

    def decide_knowledge_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        decision: str,
        actor_id: str,
        actor_type: str,
        rationale: str = "",
    ) -> dict[str, Any]:
        from unimemory.project_intelligence.proposals import KnowledgeProposalManager

        return KnowledgeProposalManager(self._get_conn()).decide_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            decision=decision,
            actor_id=actor_id,
            actor_type=actor_type,
            rationale=rationale,
        )

    def reopen_deferred_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        actor_id: str,
        note: str = "Reopened deferred proposal for review",
    ) -> dict[str, Any]:
        from unimemory.project_intelligence.proposals import KnowledgeProposalManager

        return KnowledgeProposalManager(self._get_conn()).reopen_deferred_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            actor_id=actor_id,
            note=note,
        )

    def integrate_knowledge_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        project_root: Path | str | None = None,
        expected_revision: int | None = None,
        expected_content_hash: str | None = None,
        auto_index: bool = True,
        fail_at_stage: str | None = None,
    ) -> dict[str, Any]:
        from unimemory.project_intelligence.proposals import KnowledgeProposalManager

        return KnowledgeProposalManager(self._get_conn()).integrate_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            project_root=project_root,
            expected_revision=expected_revision,
            expected_content_hash=expected_content_hash,
            auto_index=auto_index,
            fail_at_stage=fail_at_stage,
        )

    def get_knowledge_proposal(self, proposal_id: str, *, project_scope: str | None = None) -> dict[str, Any]:
        from unimemory.project_intelligence.proposals import KnowledgeProposalManager

        return KnowledgeProposalManager(self._get_conn()).get_proposal(proposal_id, project_scope=project_scope)

    def list_knowledge_proposals(
        self,
        project_scope: str,
        *,
        lifecycle_status: str | None = None,
    ) -> list[dict[str, Any]]:
        from unimemory.project_intelligence.proposals import KnowledgeProposalManager

        return KnowledgeProposalManager(self._get_conn()).list_proposals(
            project_scope=project_scope,
            lifecycle_status=lifecycle_status,
        )

    def recall_project_context(
        self,
        *,
        project_scope: str,
        query: str,
        top_k: int = 10,
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
        max_graph_hops: int = 3,
        max_graph_edges: int = 200,
    ):
        from unimemory.project_intelligence.context_retriever import ProjectContextAssembler

        return ProjectContextAssembler(self._get_conn()).recall_project_context(
            project_scope=project_scope,
            query=query,
            top_k=top_k,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
            max_graph_hops=max_graph_hops,
            max_graph_edges=max_graph_edges,
        )

    def explain_decision_history(self, project_scope: str, entity_name: str) -> dict[str, Any]:
        from unimemory.project_intelligence.context_retriever import ProjectContextAssembler

        return ProjectContextAssembler(self._get_conn()).explain_decision_history(
            project_scope=project_scope,
            entity_name=entity_name,
        )

    def analyze_change_impact(
        self,
        *,
        project_scope: str,
        input_type: str,
        input_reference: str,
        raw_content: str | None = None,
        max_depth: int = 4,
        max_nodes: int = 250,
        max_edges: int = 500,
        max_paths: int = 100,
    ) -> Any:
        from unimemory.project_intelligence.impact import ChangeImpactEngine

        return ChangeImpactEngine(self._get_conn()).analyze_change_impact(
            project_scope=project_scope,
            input_type=input_type,
            input_reference=input_reference,
            raw_content=raw_content,
            max_depth=max_depth,
            max_nodes=max_nodes,
            max_edges=max_edges,
            max_paths=max_paths,
        )

    def simulate_architecture_change(
        self,
        *,
        project_scope: str,
        proposed_changes: dict[str, Any],
    ) -> Any:
        from unimemory.project_intelligence.impact import ChangeImpactEngine

        return ChangeImpactEngine(self._get_conn()).simulate_architecture_change(
            project_scope=project_scope,
            proposed_changes=proposed_changes,
        )

    def analyze_requirement_traceability(
        self,
        *,
        project_scope: str,
        project_root: Path | str | None = None,
        stale_after_hours: float | None = None,
    ) -> Any:
        from unimemory.project_intelligence.traceability import RequirementTraceabilityEngine

        return RequirementTraceabilityEngine(self._get_conn()).analyze_requirement_traceability(
            project_scope=project_scope,
            project_root=project_root,
            stale_after_hours=stale_after_hours,
        )
