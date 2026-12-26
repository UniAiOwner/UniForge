# `uniskill.contracts`

Enforceable Phase 2 contracts for UniSkill: canonical manifests, SHA-256 artifact/manifest digests, 11-state lifecycle governance, `T0`–`T4` evidence classification, and transactional persistence.

## Files

- [`__init__.py`](__init__.py) — Public contract exports.
- [`manifest.py`](manifest.py) — `SkillManifest`, `SkillDependency`, `ProvenanceRecord`, `ResourceRequirements`, `ArtifactDigest`, `ManifestVerificationResult`, `canonicalize_manifest`, `compute_artifact_digest`, `compute_manifest_digest`, `validate_skill_id`, `validate_semver`, `verify_manifest_and_artifact`.
- [`lifecycle.py`](lifecycle.py) — `SkillLifecycleMachine`, `SkillLifecycleState`, `FORWARD_PIPELINE`, `LEGAL_TRANSITIONS`, `PolicyAuthorizationStatus`, `HumanApprovalStatus`, `GovernanceApprovalPort`, `GovernanceApprovalDecision`, `LifecycleTransitionEvent`, `LifecycleTransitionError`, `LifecycleConcurrencyError`.
- [`evidence.py`](evidence.py) — Re-exports evidence models and `ContractPersistenceStore`.
- [`evidence_models.py`](evidence_models.py) — `TrustTier`, `EvidenceType`, `TIER_MINIMUM_EVIDENCE`, `EvidenceRecord`, `DuplicateSkillVersionError`, `evaluate_trust_tier`.
- [`evidence_store.py`](evidence_store.py) — `ContractPersistenceStore` for transactional SQLite persistence of manifests, evidence, and lifecycle transitions.

## Key Invariants

- **Canonical IDs & SemVer ([`manifest.py`](manifest.py))**: `validate_skill_id` enforces `^[a-z0-9][a-z0-9_-]{1,127}$`; `validate_semver` enforces strict `MAJOR.MINOR.PATCH[-pre][+build]`.
- **Lifecycle State Machine ([`lifecycle.py`](lifecycle.py))**: Progresses along `FORWARD_PIPELINE` (`DISCOVERED` -> `PARSED` -> `IDENTIFIED` -> `INTEGRITY_VERIFIED` -> `TRUST_VERIFIED` -> `DEPENDENCIES_RESOLVED` -> `COMPATIBILITY_TESTED` -> `GOVERNANCE_APPROVED` -> `AVAILABLE`, plus `DEPRECATED` / `REVOKED`), rejecting illegal transitions (`LifecycleTransitionError`) and non-human approver IDs (`_MACHINE_APPROVER_IDS`).
- **T0–T4 Evidence Gate ([`evidence_models.py`](evidence_models.py))**: `evaluate_trust_tier()` computes the highest `TrustTier` (`T0_UNTRUSTED` through `T4_GOVERNANCE_VERIFIED`) whose `TIER_MINIMUM_EVIDENCE` requirements are all satisfied by non-revoked `EvidenceRecord` items.
