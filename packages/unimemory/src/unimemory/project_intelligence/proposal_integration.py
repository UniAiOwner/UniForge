"""UPIS Atomic Proposal Integration & FTS5 Indexing Mixin."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import db_transaction, delete_fts_entry, upsert_fts_entry
from unimemory.project_intelligence.proposal_governance import (
    ProposalIntegrationError,
    _confine_relative_path,
    _deterministic_knowledge_id,
)


class _ProposalIntegrationMixin:
    """Atomic integration and idempotent FTS5 indexing for KnowledgeProposalManager."""

    def integrate_proposal(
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
        """
        Atomically integrate an APPROVED proposal into UM-PIE `project_knowledge` inside `db_transaction`.
        Separates transactional integration (`INTEGRATED`) from FTS5 indexing (`INDEXED`).
        """
        row = self.conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (proposal_id, project_scope),
        ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found in project_scope '{project_scope}'.")

        cur_status = row["lifecycle_status"]
        if cur_status == "INDEXED":
            res = self.get_proposal(proposal_id, project_scope=project_scope)
            res["idempotent_noop"] = True
            return res
        if cur_status == "INTEGRATED":
            if auto_index:
                return self.index_integrated_proposal(
                    proposal_id=proposal_id,
                    project_scope=project_scope,
                    fail_at_stage=fail_at_stage,
                )
            res = self.get_proposal(proposal_id, project_scope=project_scope)
            res["idempotent_noop"] = True
            return res

        if cur_status != "APPROVED":
            raise ProposalIntegrationError(
                f"Integration denied: proposal '{proposal_id}' has lifecycle_status='{cur_status}', requires 'APPROVED'."
            )

        prop_rev = int(row["proposal_revision"])
        prop_hash = row["content_hash"]
        if expected_revision is not None and expected_revision != prop_rev:
            raise ProposalIntegrationError(
                f"Stale revision: expected {expected_revision}, active proposal revision is {prop_rev}."
            )
        if expected_content_hash is not None and expected_content_hash != prop_hash:
            raise ProposalIntegrationError("Stale approval content_hash mismatch.")

        approval = self.conn.execute(
            """
            SELECT * FROM approval_records
            WHERE proposal_id = ? AND project_scope = ? AND decision = 'APPROVED'
              AND proposal_revision = ? AND content_hash = ?
            ORDER BY decided_at DESC LIMIT 1
            """,
            (proposal_id, project_scope, prop_rev, prop_hash),
        ).fetchone()
        if not approval:
            raise ProposalIntegrationError(
                f"Missing matching human approval_record for proposal '{proposal_id}' rev={prop_rev}."
            )

        validation = json.loads(row["validation_json"])
        if not validation.get("valid", False):
            raise ProposalIntegrationError("Proposal failed validation gate.")
        if validation.get("blocking_reasons"):
            raise ProposalIntegrationError(
                f"Unresolved blocking conditions prevent integration: {validation['blocking_reasons']}"
            )

        if project_root is not None and not str(row["source_path"]).startswith("event://"):
            root = Path(project_root).resolve()
            src_file = _confine_relative_path(root, row["source_path"])
            live_hash = hashlib.sha256(src_file.read_bytes()).hexdigest()
            if live_hash != row["source_content_hash"]:
                raise ProposalIntegrationError(
                    f"Stale proposal: source file '{row['source_path']}' changed after analysis."
                )

        ops = self.conn.execute(
            "SELECT * FROM proposal_operations WHERE proposal_id = ? ORDER BY operation_order ASC",
            (proposal_id,),
        ).fetchall()
        now = datetime.now(UTC).isoformat()

        with db_transaction(self.conn, immediate=True):
            # Ensure source + immutable source version exist
            sid = row["source_document_id"]
            existing_src = self.conn.execute(
                "SELECT content_hash FROM project_sources WHERE source_id = ?",
                (sid,),
            ).fetchone()
            if not existing_src or existing_src["content_hash"] != row["source_content_hash"]:
                self.conn.execute(
                    """
                    INSERT INTO project_sources (
                        source_id, project_scope, source_type, relative_path, content_hash,
                        source_version, authority_level, parser_version, status, error_message,
                        first_seen_at, last_seen_at, last_processed_at, deleted_at
                    ) VALUES (?, ?, ?, ?, ?, '1.0', ?, '1.0.0', 'ACTIVE', '', ?, ?, ?, NULL)
                    ON CONFLICT(source_id) DO UPDATE SET
                        content_hash = excluded.content_hash,
                        source_type = excluded.source_type,
                        authority_level = excluded.authority_level,
                        last_seen_at = excluded.last_seen_at,
                        last_processed_at = excluded.last_processed_at,
                        deleted_at = NULL
                    """,
                    (
                        sid,
                        project_scope,
                        row["source_category"],
                        row["source_path"],
                        row["source_content_hash"],
                        row["source_category"],
                        now,
                        now,
                        now,
                    ),
                )
                prev_ver = self.conn.execute(
                    "SELECT version_id FROM project_source_versions WHERE source_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                    (sid,),
                ).fetchone()
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO project_source_versions (
                        version_id, source_id, project_scope, relative_path, content_hash,
                        source_version, authority_level, parser_version, supersedes_version_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, '1.0', ?, '1.0.0', ?, ?)
                    """,
                    (
                        row["source_version_id"],
                        sid,
                        project_scope,
                        row["source_path"],
                        row["source_content_hash"],
                        row["source_category"],
                        prev_ver["version_id"] if prev_ver else None,
                        now,
                    ),
                )

            for op in ops:
                if op["status"] == "APPLIED":
                    continue
                item = json.loads(op["payload_json"])
                payload = item["payload"]
                op_type = op["operation_type"]
                if op_type in ("CONFLICT_HOLD", "UNRESOLVED_HOLD"):
                    raise ProposalIntegrationError(f"Cannot execute hold operation {op['operation_id']}")

                max_rev_row = self.conn.execute(
                    """
                    SELECT COALESCE(MAX(revision), 0) AS r FROM project_knowledge
                    WHERE project_scope = ? AND lower(canonical_name) = lower(?)
                    """,
                    (project_scope, item["canonical_name"]),
                ).fetchone()
                next_rev = int(max_rev_row["r"]) + 1
                new_kid = _deterministic_knowledge_id(
                    project_scope, sid, item["entity_type"], item["canonical_name"], next_rev
                )

                if op_type in ("REPLACE", "EXTEND") and item.get("existing_knowledge_id"):
                    self.conn.execute(
                        "UPDATE project_knowledge SET is_current = 0, tx_to = ? WHERE knowledge_id = ?",
                        (now, item["existing_knowledge_id"]),
                    )

                if op_type == "SUPERSEDE":
                    sup_ids = payload.get("superseded_target_ids") or (
                        [item["existing_knowledge_id"]] if item.get("existing_knowledge_id") else []
                    )
                    for target_id in sup_ids:
                        old_target = self.conn.execute(
                            "SELECT * FROM project_knowledge WHERE knowledge_id = ?",
                            (target_id,),
                        ).fetchone()
                        self.conn.execute(
                            """
                            UPDATE project_knowledge
                            SET superseded_by = ?, is_current = 0, valid_to = ?, tx_to = ?
                            WHERE knowledge_id = ?
                            """,
                            (new_kid, now, now, target_id),
                        )
                        if old_target:
                            sup_rev = int(old_target["revision"]) + 1
                            sup_kid = _deterministic_knowledge_id(
                                project_scope,
                                old_target["source_id"],
                                old_target["entity_type"],
                                old_target["canonical_name"],
                                sup_rev,
                            )
                            self.conn.execute(
                                """
                                INSERT OR IGNORE INTO project_knowledge (
                                    knowledge_id, project_scope, entity_type, canonical_name, description,
                                    source_id, source_section, extraction_method, confidence,
                                    plan_status, implementation_status, verification_status, deployment_status,
                                    revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'SUPERSEDED', ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                                """,
                                (
                                    sup_kid,
                                    old_target["project_scope"],
                                    old_target["entity_type"],
                                    old_target["canonical_name"],
                                    old_target["description"],
                                    old_target["source_id"],
                                    old_target["source_section"],
                                    old_target["extraction_method"],
                                    float(old_target["confidence"]),
                                    old_target["implementation_status"],
                                    old_target["verification_status"],
                                    old_target["deployment_status"],
                                    sup_rev,
                                    new_kid,
                                    old_target["valid_from"],
                                    now,
                                    now,
                                    now,
                                    old_target["metadata_json"],
                                ),
                            )

                if fail_at_stage == "after_close_old":
                    raise RuntimeError("Injected integration failure after_close_old")

                meta_out = {
                    **(payload.get("metadata") or {}),
                    "proposal_id": proposal_id,
                    "approval_id": approval["approval_id"],
                    "classification": item["classification"],
                }
                self.conn.execute(
                    """
                    INSERT INTO project_knowledge (
                        knowledge_id, project_scope, entity_type, canonical_name, description,
                        source_id, source_section, extraction_method, confidence,
                        plan_status, implementation_status, verification_status, deployment_status,
                        revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'NOT_DEPLOYED', ?, NULL, ?, NULL, 1, ?, NULL, ?)
                    """,
                    (
                        new_kid,
                        project_scope,
                        item["entity_type"],
                        item["canonical_name"],
                        item["description"],
                        sid,
                        item["source_provenance"]["source_section"],
                        item["source_provenance"]["extraction_method"],
                        float(item["confidence"]),
                        payload["plan_status"],
                        payload["implementation_status"],
                        payload["verification_status"],
                        next_rev,
                        now,
                        now,
                        json.dumps(meta_out),
                    ),
                )

                if fail_at_stage == "after_insert_new":
                    raise RuntimeError("Injected integration failure after_insert_new")

                self.conn.execute(
                    "UPDATE proposal_operations SET status = 'APPLIED', applied_at = ?, target_knowledge_id = ? WHERE operation_id = ?",
                    (now, new_kid, op["operation_id"]),
                )

            if fail_at_stage == "before_commit":
                raise RuntimeError("Injected integration failure before_commit")

            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status="APPROVED",
                to_status="INTEGRATED",
                actor_id=approval["actor_id"],
                note=f"Atomically integrated {len(ops)} operation(s)",
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = 'INTEGRATED', integrated_at = ?, updated_at = ?, last_error = '' WHERE proposal_id = ?",
                (now, now, proposal_id),
            )

        if auto_index:
            return self.index_integrated_proposal(
                proposal_id=proposal_id,
                project_scope=project_scope,
                fail_at_stage=fail_at_stage,
            )

        res = self.get_proposal(proposal_id, project_scope=project_scope)
        res["idempotent_noop"] = False
        return res

    def index_integrated_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        fail_at_stage: str | None = None,
    ) -> dict[str, Any]:
        """Idempotently refresh FTS5 and semantic triplets for an INTEGRATED proposal, then transition to INDEXED."""
        row = self.conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (proposal_id, project_scope),
        ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found in project_scope '{project_scope}'.")
        if row["lifecycle_status"] == "INDEXED":
            res = self.get_proposal(proposal_id, project_scope=project_scope)
            res["idempotent_noop"] = True
            return res
        if row["lifecycle_status"] != "INTEGRATED":
            raise ProposalIntegrationError(
                f"Cannot index proposal in lifecycle_status='{row['lifecycle_status']}' (requires 'INTEGRATED')."
            )

        if fail_at_stage == "during_indexing":
            now_err = datetime.now(UTC).isoformat()
            with db_transaction(self.conn, immediate=True):
                self.conn.execute(
                    "UPDATE knowledge_proposals SET last_error = 'Injected failure during_indexing', updated_at = ? WHERE proposal_id = ?",
                    (now_err, proposal_id),
                )
            raise RuntimeError("Injected failure during_indexing")

        comparison = json.loads(row["comparison_json"])
        now = datetime.now(UTC).isoformat()
        with db_transaction(self.conn, immediate=True):
            # Refresh FTS for all items in this project's source_document_id (retire closed rows, upsert current)
            src_rows = self.conn.execute(
                "SELECT * FROM project_knowledge WHERE project_scope = ? AND source_id = ?",
                (project_scope, row["source_document_id"]),
            ).fetchall()
            for r in src_rows:
                if r["is_current"]:
                    upsert_fts_entry(
                        self.conn,
                        doc_id=r["knowledge_id"],
                        tier_name="project_knowledge",
                        entity_key=r["canonical_name"],
                        content_text=f"{r['entity_type']} {r['canonical_name']} {r['description']} {r['source_section']} Plan={r['plan_status']} Impl={r['implementation_status']} Ver={r['verification_status']}",
                        project=project_scope,
                    )
                else:
                    delete_fts_entry(self.conn, doc_id=r["knowledge_id"], tier_name="project_knowledge")

            # Also ensure replaced/extended/superseded target IDs from other sources are removed from current FTS
            for op in self.conn.execute("SELECT payload_json FROM proposal_operations WHERE proposal_id = ?", (proposal_id,)).fetchall():
                item = json.loads(op["payload_json"])
                if item.get("existing_knowledge_id"):
                    delete_fts_entry(self.conn, doc_id=item["existing_knowledge_id"], tier_name="project_knowledge")
                for sup_id in item["payload"].get("superseded_target_ids", []):
                    delete_fts_entry(self.conn, doc_id=sup_id, tier_name="project_knowledge")

            for rel in comparison.get("relations", []):
                self.semantic.add_fact(
                    subject=rel["subject"],
                    predicate=rel["predicate"],
                    target_object=rel["obj"],
                    confidence=float(rel.get("confidence", 1.0)),
                    provenance=f"upis_proposal:{project_scope}:{proposal_id}",
                    authority=row["source_category"],
                )

            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status="INTEGRATED",
                to_status="INDEXED",
                actor_id="upis-indexer",
                note="Refreshed FTS5 & semantic triplets idempotently",
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = 'INDEXED', indexed_at = ?, updated_at = ?, last_error = '' WHERE proposal_id = ?",
                (now, now, proposal_id),
            )

        return self.get_proposal(proposal_id, project_scope=project_scope)

