# UNISKILL Manifest Contract (WS-03)

- **Implementation:** `packages/uniskill/src/uniskill/contracts/manifest.py`
- **Identity & Metadata:** `SkillManifest` enforces canonical `skill_id` (`^[a-z0-9][a-z0-9_-]{1,127}$`), strict SemVer (`version`, `min_uniskill_api`, `schema_version`), non-empty `capabilities`, typed `SkillDependency` list, `ResourceRequirements`, `required_permissions`, `artifact_format`, and `ProvenanceRecord`.
- **Integrity & Provenance:**
  - `compute_manifest_digest()` computes deterministic SHA-256 over canonical JSON (`sort_keys=True`, `separators=(",", ":")`).
  - `compute_artifact_digest()` computes SHA-256 over all files inside the skill directory (`SKILL.md`, `scripts/`, `references/`, configs).
  - `verify_manifest_and_artifact()` detects artifact/manifest mismatches, undeclared/modified files, and signature verification failures.
- **Immutability:** `ContractPersistenceStore.register_manifest()` enforces unique `(skill_id, version)` primary keys and raises `DuplicateSkillVersionError` on overwrite attempts.
