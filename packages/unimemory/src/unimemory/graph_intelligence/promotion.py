"""P8 Part B: Governed UPIS Promotion, Ed25519 Approval Verification & Rollback."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import Field

from unimemory.db import db_transaction
from unimemory.graph_intelligence.contracts import ContractModel
from unimemory.graph_intelligence.shadow import ShadowObservation, ShadowPredictionStore
from unimemory.project_intelligence.proposals import (
    ApprovalGovernanceError,
    KnowledgeProposalManager,
)
from unimemory.semantic import SemanticGraphManager


class PromotionGovernanceError(PermissionError):
    """Raised when governed promotion preconditions (evidence, scope, or UniGov Ed25519) fail."""


class PromotionRecord(ContractModel):
    promotion_id: str = Field(min_length=1)
    observation_id: str = Field(min_length=1)
    proposal_id: str = Field(min_length=1)
    project_scope: str = Field(min_length=1)
    fact_id: str = Field(min_length=1)
    approval_request_id: str = Field(min_length=1)
    rollback_token: str = Field(min_length=1)
    rolled_back: bool = False
    promoted_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    rolled_back_at: str | None = None


class GovernedPromotionPipeline:
    """Stages shadow candidates through UPIS and promotes only with verified UniGov Ed25519 approval."""

    def __init__(
        self,
        *,
        conn: sqlite3.Connection,
        shadow_store: ShadowPredictionStore,
        project_scope: str,
        expected_database_path: Path | str | None = None,
    ) -> None:
        self.conn = conn
        self.shadow_store = shadow_store
        self.project_scope = project_scope
        self.proposal_manager = KnowledgeProposalManager(
            conn,
            project_scope=project_scope,
            expected_database_path=expected_database_path,
        )
        self.semantic = SemanticGraphManager(
            conn,
            project_scope=project_scope,
            expected_database_path=expected_database_path,
        )
        self._init_promotion_table()

    def _init_promotion_table(self) -> None:
        with db_transaction(self.conn):
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS graph_intelligence_promotions (
                    promotion_id TEXT PRIMARY KEY,
                    observation_id TEXT NOT NULL,
                    proposal_id TEXT NOT NULL,
                    project_scope TEXT NOT NULL,
                    fact_id TEXT NOT NULL,
                    approval_request_id TEXT NOT NULL,
                    rollback_token TEXT NOT NULL,
                    rolled_back INTEGER NOT NULL DEFAULT 0,
                    promoted_at TEXT NOT NULL,
                    rolled_back_at TEXT
                )
                """
            )

    def stage_shadow_candidate(
        self,
        observation: ShadowObservation,
        *,
        actor_id: str = "um-gif-shadow",
    ) -> dict[str, Any]:
        """Stage a verified ShadowObservation as a UPIS KnowledgeProposal (never auto-approved)."""
        if not observation.evidence:
            raise PromotionGovernanceError("Cannot stage shadow candidate without EvidenceReference provenance.")
        if observation.project_id not in (self.project_scope, "GLOBAL"):
            raise PromotionGovernanceError(
                f"Shadow observation project_id '{observation.project_id}' mismatches pipeline scope '{self.project_scope}'."
            )

        payload = {
            "observation_id": observation.observation_id,
            "snapshot_id": observation.snapshot_id,
            "source_revision": observation.source_revision,
            "engine_id": observation.engine_id,
            "source_node_id": observation.source_node_id,
            "target_node_id": observation.target_node_id,
            "predicate": observation.predicate,
            "calibrated_confidence": observation.calibrated_confidence,
            "evidence_ids": [e.source_id for e in observation.evidence],
        }
        raw_text = json.dumps(payload, sort_keys=True, indent=2)
        rel_path = f"shadow_candidates/{observation.observation_id}.json"
        staged = self.proposal_manager.stage_evidence_proposal(
            project_scope=self.project_scope,
            source_path=rel_path,
            raw_text=raw_text,
            actor_id=actor_id,
        )
        self.shadow_store.append_audit_event(
            observation.observation_id,
            "PROPOSAL_STAGED",
            f"proposal_id={staged['proposal_id']}",
        )
        return staged

    def promote_with_approval(
        self,
        observation: ShadowObservation,
        *,
        proposal_id: str,
        governance_db_path: Path | str,
        approval_request_id: str,
        subject: str | None = None,
        target_object: str | None = None,
        rationale: str = "",
    ) -> PromotionRecord:
        """Verify Ed25519 UniGov approval + evidence + scope, then promote into authoritative memory."""
        if not observation.evidence:
            raise PromotionGovernanceError("Promotion denied: shadow observation lacks EvidenceReference.")
        if observation.project_id not in (self.project_scope, "GLOBAL"):
            raise PromotionGovernanceError("Promotion denied: cross-project scope mismatch.")
        if not approval_request_id.strip():
            raise ApprovalGovernanceError("Promotion denied: UniGov approval_request_id is required.")

        # Fails closed if UniGov DB is missing, signature/nonce/expiry invalid, or actor is non-human
        self.proposal_manager.approve_with_unigov(
            proposal_id=proposal_id,
            project_scope=self.project_scope,
            governance_db_path=governance_db_path,
            approval_request_id=approval_request_id,
            decision="APPROVED",
            rationale=rationale,
        )

        subj = subject or observation.source_node_id
        obj = target_object or observation.target_node_id
        fact_id = f"gif_fact_{hashlib.sha256(f'{observation.observation_id}|{proposal_id}'.encode()).hexdigest()[:12]}"
        fact = self.semantic.add_fact(
            subj,
            observation.predicate,
            obj,
            confidence=observation.calibrated_confidence,
            fact_id=fact_id,
            provenance=f"upis:{proposal_id}:unigov:{approval_request_id}",
            authority="human_approved",
        )

        promotion_id = f"prom-{uuid.uuid4().hex[:12]}"
        rollback_token = f"rb-{hashlib.sha256(f'{promotion_id}:{fact.fact_id}:{uuid.uuid4().hex}'.encode()).hexdigest()[:16]}"
        record = PromotionRecord(
            promotion_id=promotion_id,
            observation_id=observation.observation_id,
            proposal_id=proposal_id,
            project_scope=self.project_scope,
            fact_id=fact.fact_id,
            approval_request_id=approval_request_id,
            rollback_token=rollback_token,
        )
        with db_transaction(self.conn):
            self.conn.execute(
                """
                INSERT INTO graph_intelligence_promotions (
                    promotion_id, observation_id, proposal_id, project_scope,
                    fact_id, approval_request_id, rollback_token, rolled_back, promoted_at, rolled_back_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, NULL)
                """,
                (
                    record.promotion_id,
                    record.observation_id,
                    record.proposal_id,
                    record.project_scope,
                    record.fact_id,
                    record.approval_request_id,
                    record.rollback_token,
                    record.promoted_at,
                ),
            )
        self.shadow_store.append_audit_event(
            observation.observation_id,
            "FACT_PROMOTED",
            f"promotion_id={record.promotion_id} fact_id={record.fact_id}",
        )
        return record

    def rollback_promotion(
        self,
        promotion_id: str,
        *,
        rollback_token: str,
        reason: str = "governed_rollback",
    ) -> PromotionRecord:
        """Revoke a promoted fact in authoritative memory using its immutable rollback token."""
        row = self.conn.execute(
            "SELECT * FROM graph_intelligence_promotions WHERE promotion_id = ?",
            (promotion_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Promotion '{promotion_id}' not found.")
        if str(row["rollback_token"]) != rollback_token:
            raise PromotionGovernanceError("Invalid rollback_token.")

        now = datetime.now(UTC).isoformat()
        with db_transaction(self.conn):
            self.conn.execute(
                """
                UPDATE semantic_triplets
                SET is_current = 0, tx_to = ?, authority = 'revoked'
                WHERE fact_id = ?
                """,
                (now, row["fact_id"]),
            )
            self.conn.execute(
                """
                UPDATE graph_intelligence_promotions
                SET rolled_back = 1, rolled_back_at = ?
                WHERE promotion_id = ?
                """,
                (now, promotion_id),
            )

        self.shadow_store.append_audit_event(
            str(row["observation_id"]),
            "PROMOTION_ROLLED_BACK",
            f"promotion_id={promotion_id} fact_id={row['fact_id']} reason={reason}",
        )
        return PromotionRecord(
            promotion_id=str(row["promotion_id"]),
            observation_id=str(row["observation_id"]),
            proposal_id=str(row["proposal_id"]),
            project_scope=str(row["project_scope"]),
            fact_id=str(row["fact_id"]),
            approval_request_id=str(row["approval_request_id"]),
            rollback_token=str(row["rollback_token"]),
            rolled_back=True,
            promoted_at=str(row["promoted_at"]),
            rolled_back_at=now,
        )
