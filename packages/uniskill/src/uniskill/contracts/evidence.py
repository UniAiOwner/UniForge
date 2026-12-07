"""WS-05: Evidence Contract, T0-T4 Trust Classification, and Transactional Persistence."""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set

from pydantic import BaseModel, Field

from uniskill.contracts.lifecycle import (
    GovernanceApprovalPort,
    LifecycleConcurrencyError,
    LifecycleTransitionEvent,
    SkillLifecycleMachine,
    SkillLifecycleState,
)
from uniskill.contracts.manifest import SkillManifest, compute_manifest_digest


class TrustTier(StrEnum):
    T0_UNTRUSTED = "T0"
    T1_PARSED = "T1"
    T2_INTEGRITY_VERIFIED = "T2"
    T3_COMPATIBILITY_TESTED = "T3"
    T4_GOVERNANCE_VERIFIED = "T4"


class EvidenceType(StrEnum):
    PARSE_VALIDATION = "PARSE_VALIDATION"
    INTEGRITY_DIGEST = "INTEGRITY_DIGEST"
    PROVENANCE_SIGNATURE = "PROVENANCE_SIGNATURE"
    DEPENDENCY_RESOLUTION = "DEPENDENCY_RESOLUTION"
    COMPATIBILITY_TEST = "COMPATIBILITY_TEST"
    GOVERNANCE_APPROVAL = "GOVERNANCE_APPROVAL"
    INDEPENDENT_VERIFICATION = "INDEPENDENT_VERIFICATION"


TIER_MINIMUM_EVIDENCE: Dict[TrustTier, FrozenSet[EvidenceType]] = {
    TrustTier.T0_UNTRUSTED: frozenset(),
    TrustTier.T1_PARSED: frozenset({EvidenceType.PARSE_VALIDATION}),
    TrustTier.T2_INTEGRITY_VERIFIED: frozenset({
        EvidenceType.PARSE_VALIDATION,
        EvidenceType.INTEGRITY_DIGEST,
        EvidenceType.PROVENANCE_SIGNATURE,
    }),
    TrustTier.T3_COMPATIBILITY_TESTED: frozenset({
        EvidenceType.PARSE_VALIDATION,
        EvidenceType.INTEGRITY_DIGEST,
        EvidenceType.PROVENANCE_SIGNATURE,
        EvidenceType.DEPENDENCY_RESOLUTION,
        EvidenceType.COMPATIBILITY_TEST,
    }),
    TrustTier.T4_GOVERNANCE_VERIFIED: frozenset({
        EvidenceType.PARSE_VALIDATION,
        EvidenceType.INTEGRITY_DIGEST,
        EvidenceType.PROVENANCE_SIGNATURE,
        EvidenceType.DEPENDENCY_RESOLUTION,
        EvidenceType.COMPATIBILITY_TEST,
        EvidenceType.GOVERNANCE_APPROVAL,
        EvidenceType.INDEPENDENT_VERIFICATION,
    }),
}


class EvidenceRecord(BaseModel):
    """Immutable verifiable evidence artifact bound to a specific skill version."""

    evidence_id: str = Field(..., min_length=1)
    skill_id: str = Field(..., min_length=1)
    skill_version: str = Field(..., min_length=1)
    evidence_type: EvidenceType
    issuer_id: str = Field(..., min_length=1)
    verifier_id: str = Field(..., min_length=1)
    purpose: str = Field(..., min_length=1)
    issued_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    artifact_digest: str = Field(..., min_length=8)
    details: Dict[str, Any] = Field(default_factory=dict)
    payload_digest: str = ""
    revoked: bool = False
    revocation_reason: Optional[str] = None

    def model_post_init(self, __context: Any) -> None:
        if not self.payload_digest:
            object.__setattr__(self, "payload_digest", self.compute_payload_digest())

    def compute_payload_digest(self) -> str:
        body = {
            "evidence_id": self.evidence_id,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "evidence_type": self.evidence_type.value,
            "issuer_id": self.issuer_id,
            "verifier_id": self.verifier_id,
            "purpose": self.purpose,
            "issued_at": self.issued_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "artifact_digest": self.artifact_digest,
            "details": self.details,
        }
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def verify_integrity(self) -> bool:
        return self.payload_digest == self.compute_payload_digest()

    def is_fresh(self, now: Optional[datetime] = None) -> bool:
        if self.revoked:
            return False
        if self.expires_at is None:
            return True
        ref = now or datetime.now(timezone.utc)
        exp = self.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return ref < exp


def evaluate_trust_tier(
    records: List[EvidenceRecord],
    *,
    expected_artifact_digest: str,
    now: Optional[datetime] = None,
) -> TrustTier:
    """Deterministically derives highest satisfied TrustTier (T0-T4) from valid evidence."""
    valid_types: Set[EvidenceType] = set()
    for rec in records:
        if rec.revoked:
            continue
        if not rec.verify_integrity():
            continue
        if not rec.is_fresh(now=now):
            continue
        if rec.artifact_digest != expected_artifact_digest:
            continue
        valid_types.add(rec.evidence_type)

    for tier in (
        TrustTier.T4_GOVERNANCE_VERIFIED,
        TrustTier.T3_COMPATIBILITY_TESTED,
        TrustTier.T2_INTEGRITY_VERIFIED,
        TrustTier.T1_PARSED,
    ):
        if TIER_MINIMUM_EVIDENCE[tier].issubset(valid_types):
            return tier
    return TrustTier.T0_UNTRUSTED


class DuplicateSkillVersionError(ValueError):
    """Raised when attempting to overwrite an immutable published (skill_id, version)."""


class ContractPersistenceStore:
    """Transactional SQLite WAL store for manifests, lifecycle states, evidence, and append-only audit history."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS skill_manifests (
                    skill_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    manifest_digest TEXT NOT NULL,
                    artifact_digest TEXT NOT NULL,
                    manifest_json TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (skill_id, version)
                );

                CREATE TABLE IF NOT EXISTS skill_lifecycle_state (
                    skill_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    current_state TEXT NOT NULL,
                    trust_tier TEXT NOT NULL DEFAULT 'T0',
                    event_version INTEGER NOT NULL DEFAULT 0,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (skill_id, version),
                    FOREIGN KEY (skill_id, version) REFERENCES skill_manifests(skill_id, version)
                );

                CREATE TABLE IF NOT EXISTS skill_evidence (
                    evidence_id TEXT PRIMARY KEY,
                    skill_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    evidence_type TEXT NOT NULL,
                    issuer_id TEXT NOT NULL,
                    verifier_id TEXT NOT NULL,
                    artifact_digest TEXT NOT NULL,
                    payload_digest TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    revocation_reason TEXT,
                    record_json TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (skill_id, version) REFERENCES skill_manifests(skill_id, version)
                );

                CREATE TABLE IF NOT EXISTS skill_audit_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    skill_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    event_version INTEGER NOT NULL,
                    from_state TEXT NOT NULL,
                    to_state TEXT NOT NULL,
                    evidence_ids_json TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    governance_decision_id TEXT,
                    reason TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TRIGGER IF NOT EXISTS trg_skill_audit_no_update
                BEFORE UPDATE ON skill_audit_history
                BEGIN
                    SELECT RAISE(ABORT, 'skill_audit_history is append-only');
                END;

                CREATE TRIGGER IF NOT EXISTS trg_skill_audit_no_delete
                BEFORE DELETE ON skill_audit_history
                BEGIN
                    SELECT RAISE(ABORT, 'skill_audit_history is append-only');
                END;

                CREATE TABLE IF NOT EXISTS trust_assessments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    assessment_id TEXT NOT NULL,
                    skill_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    trusted INTEGER NOT NULL,
                    admission_eligible INTEGER NOT NULL,
                    trust_tier TEXT NOT NULL,
                    policy_version TEXT NOT NULL,
                    input_snapshot_hash TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS trust_invalidation_events (
                    event_id TEXT PRIMARY KEY,
                    skill_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    trigger_type TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    def register_manifest(self, manifest: SkillManifest, artifact_digest: str) -> str:
        """Registers an immutable (skill_id, version) manifest and initializes DISCOVERED state."""
        manifest_digest = compute_manifest_digest(manifest)
        manifest_json = manifest.model_dump_json()

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT 1 FROM skill_manifests WHERE skill_id = ? AND version = ?",
                (manifest.skill_id, manifest.version),
            ).fetchone()
            if existing:
                raise DuplicateSkillVersionError(
                    f"Immutable version conflict: {manifest.skill_id}@{manifest.version} already exists."
                )

            conn.execute(
                """
                INSERT INTO skill_manifests (skill_id, version, manifest_digest, artifact_digest, manifest_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (manifest.skill_id, manifest.version, manifest_digest, artifact_digest, manifest_json),
            )
            conn.execute(
                """
                INSERT INTO skill_lifecycle_state (skill_id, version, current_state, trust_tier, event_version)
                VALUES (?, ?, ?, ?, 0)
                """,
                (manifest.skill_id, manifest.version, SkillLifecycleState.DISCOVERED.value, TrustTier.T0_UNTRUSTED.value),
            )
            conn.commit()
            return manifest_digest
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get_state(self, skill_id: str, version: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT s.current_state, s.trust_tier, s.event_version, m.artifact_digest, m.manifest_digest
                FROM skill_lifecycle_state s
                JOIN skill_manifests m ON m.skill_id = s.skill_id AND m.version = s.version
                WHERE s.skill_id = ? AND s.version = ?
                """,
                (skill_id, version),
            ).fetchone()
        if not row:
            return None
        return {
            "skill_id": skill_id,
            "version": version,
            "current_state": SkillLifecycleState(row[0]),
            "trust_tier": TrustTier(row[1]),
            "event_version": row[2],
            "artifact_digest": row[3],
            "manifest_digest": row[4],
        }

    def list_evidence(self, skill_id: str, version: str) -> List[EvidenceRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT record_json, revoked, revocation_reason FROM skill_evidence WHERE skill_id = ? AND version = ?",
                (skill_id, version),
            ).fetchall()
        records: List[EvidenceRecord] = []
        for record_json, revoked, rev_reason in rows:
            rec = EvidenceRecord.model_validate_json(record_json)
            if revoked:
                rec.revoked = True
                rec.revocation_reason = rev_reason
            records.append(rec)
        return records

    def transition_with_evidence(
        self,
        *,
        skill_id: str,
        version: str,
        target_state: SkillLifecycleState,
        new_evidence: Optional[List[EvidenceRecord]] = None,
        referenced_evidence_ids: Optional[List[str]] = None,
        actor_id: str = "uniskill-contract",
        governance_port: Optional[GovernanceApprovalPort] = None,
        reason: str = "",
    ) -> LifecycleTransitionEvent:
        """Atomically validates evidence, transitions lifecycle state, updates TrustTier, and appends audit history."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT s.current_state, s.event_version, m.artifact_digest
                FROM skill_lifecycle_state s
                JOIN skill_manifests m ON m.skill_id = s.skill_id AND m.version = s.version
                WHERE s.skill_id = ? AND s.version = ?
                """,
                (skill_id, version),
            ).fetchone()
            if not row:
                raise ValueError(f"Unregistered skill version: {skill_id}@{version}")

            current_state = SkillLifecycleState(row[0])
            event_version = int(row[1])
            artifact_digest = row[2]

            # Persist and validate new evidence first inside the transaction
            ev_ids: List[str] = list(referenced_evidence_ids or [])
            for rec in new_evidence or []:
                if rec.skill_id != skill_id or rec.skill_version != version:
                    raise ValueError(f"Evidence {rec.evidence_id} does not match {skill_id}@{version}")
                if not rec.verify_integrity():
                    raise ValueError(f"Evidence {rec.evidence_id} failed payload integrity verification")
                if not rec.is_fresh():
                    raise ValueError(f"Evidence {rec.evidence_id} is expired or revoked")
                conn.execute(
                    """
                    INSERT INTO skill_evidence (
                        evidence_id, skill_id, version, evidence_type, issuer_id, verifier_id,
                        artifact_digest, payload_digest, revoked, revocation_reason, record_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec.evidence_id,
                        rec.skill_id,
                        rec.skill_version,
                        rec.evidence_type.value,
                        rec.issuer_id,
                        rec.verifier_id,
                        rec.artifact_digest,
                        rec.payload_digest,
                        1 if rec.revoked else 0,
                        rec.revocation_reason,
                        rec.model_dump_json(),
                    ),
                )
                if rec.evidence_id not in ev_ids:
                    ev_ids.append(rec.evidence_id)

            # Verify referenced evidence IDs exist, belong to this skill version, and are fresh/valid
            if ev_ids:
                placeholders = ",".join("?" for _ in ev_ids)
                ev_rows = conn.execute(
                    f"""
                    SELECT evidence_id, record_json, revoked, revocation_reason
                    FROM skill_evidence
                    WHERE skill_id = ? AND version = ? AND evidence_id IN ({placeholders})
                    """,
                    [skill_id, version, *ev_ids],
                ).fetchall()
                found_map = {r[0]: r for r in ev_rows}
                for eid in ev_ids:
                    if eid not in found_map:
                        raise ValueError(f"Evidence reference '{eid}' not found for {skill_id}@{version}")
                    rec = EvidenceRecord.model_validate_json(found_map[eid][1])
                    if found_map[eid][2]:
                        raise ValueError(f"Referenced evidence '{eid}' has been revoked")
                    if not rec.verify_integrity() or not rec.is_fresh():
                        raise ValueError(f"Referenced evidence '{eid}' failed integrity or freshness check")

            machine = SkillLifecycleMachine(
                skill_id=skill_id,
                version=version,
                initial_state=current_state,
                event_version=event_version,
            )
            event = machine.transition(
                target_state,
                evidence_ids=ev_ids,
                actor_id=actor_id,
                expected_version=event_version,
                governance_port=governance_port,
                reason=reason,
            )

            all_rows = conn.execute(
                "SELECT record_json, revoked, revocation_reason FROM skill_evidence WHERE skill_id = ? AND version = ?",
                (skill_id, version),
            ).fetchall()
            all_records: List[EvidenceRecord] = []
            for rjson, rev, rev_reason in all_rows:
                rec = EvidenceRecord.model_validate_json(rjson)
                if rev:
                    rec.revoked = True
                    rec.revocation_reason = rev_reason
                all_records.append(rec)
            trust_tier = evaluate_trust_tier(all_records, expected_artifact_digest=artifact_digest)

            if target_state == SkillLifecycleState.AVAILABLE and trust_tier != TrustTier.T4_GOVERNANCE_VERIFIED:
                raise ValueError(
                    f"Cannot mark {skill_id}@{version} AVAILABLE with trust tier {trust_tier.value}; T4 required."
                )

            cur = conn.execute(
                """
                UPDATE skill_lifecycle_state
                SET current_state = ?, trust_tier = ?, event_version = ?, updated_at = CURRENT_TIMESTAMP
                WHERE skill_id = ? AND version = ? AND event_version = ?
                """,
                (target_state.value, trust_tier.value, event.event_version, skill_id, version, event_version),
            )
            if cur.rowcount != 1:
                raise LifecycleConcurrencyError(f"Optimistic concurrency conflict updating {skill_id}@{version}")

            conn.execute(
                """
                INSERT INTO skill_audit_history (
                    skill_id, version, event_version, from_state, to_state,
                    evidence_ids_json, actor_id, governance_decision_id, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    skill_id,
                    version,
                    event.event_version,
                    event.from_state.value,
                    event.to_state.value,
                    json.dumps(event.evidence_ids),
                    event.actor_id,
                    event.governance_decision_id,
                    event.reason,
                ),
            )
            conn.commit()
            return event
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def revoke_evidence(self, evidence_id: str, reason: str) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                "UPDATE skill_evidence SET revoked = 1, revocation_reason = ? WHERE evidence_id = ?",
                (reason, evidence_id),
            )
            if cur.rowcount != 1:
                raise ValueError(f"Evidence '{evidence_id}' not found.")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get_audit_history(self, skill_id: str, version: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT event_version, from_state, to_state, evidence_ids_json, actor_id, governance_decision_id, reason, created_at
                FROM skill_audit_history
                WHERE skill_id = ? AND version = ?
                ORDER BY event_version ASC
                """,
                (skill_id, version),
            ).fetchall()
        return [
            {
                "event_version": r[0],
                "from_state": r[1],
                "to_state": r[2],
                "evidence_ids": json.loads(r[3]),
                "actor_id": r[4],
                "governance_decision_id": r[5],
                "reason": r[6],
                "created_at": r[7],
            }
            for r in rows
        ]

    def backup_to(self, backup_path: Path) -> None:
        backup_path = Path(backup_path)
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as src, sqlite3.connect(backup_path) as dst:
            src.backup(dst)

    def restore_from(self, backup_path: Path) -> None:
        backup_path = Path(backup_path)
        if not backup_path.exists():
            raise FileNotFoundError(f"Backup database not found: {backup_path}")
        with sqlite3.connect(backup_path) as check_conn:
            integrity = check_conn.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError(f"Backup failed integrity check: {integrity}")
        shutil.copy2(backup_path, self.db_path)

    def save_trust_assessment(self, report: Any) -> None:
        """Persists an immutable trust assessment snapshot to trust_assessments."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                INSERT INTO trust_assessments (
                    assessment_id, skill_id, version, trusted, admission_eligible,
                    trust_tier, policy_version, input_snapshot_hash, report_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report.assessment_id,
                    report.skill_id,
                    report.version,
                    1 if report.trusted else 0,
                    1 if report.admission_eligible else 0,
                    report.trust_tier.value,
                    report.policy_version,
                    report.input_snapshot_hash,
                    report.model_dump_json(),
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def list_trust_assessments(self, skill_id: str, version: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT report_json FROM trust_assessments WHERE skill_id = ?"
        params: List[Any] = [skill_id]
        if version is not None:
            query += " AND version = ?"
            params.append(version)
        query += " ORDER BY id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [json.loads(r[0]) for r in rows]

    def record_trust_invalidation(self, *, event_id: str, skill_id: str, version: str, trigger_type: str, reason: str) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                INSERT INTO trust_invalidation_events (event_id, skill_id, version, trigger_type, reason)
                VALUES (?, ?, ?, ?, ?)
                """,
                (event_id, skill_id, version, trigger_type, reason),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
