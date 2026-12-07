# WS-06 Skill Trust Engine Certification Report

- **Branch:** `feature/uniskill-hardening` (`master` untouched)
- **Scope:** Full 7-component Skill Trust Engine (`WS-06.1`–`WS-06.8`)
- **Modules:**
  - `packages/uniskill/src/uniskill/trust.py`
  - `packages/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/uniskill/src/uniskill/dependencies.py` (`max_depth` / `max_nodes` bounds)
  - `packages/uniskill/src/uniskill/contracts/manifest.py` (`source_type`, `source_digest`, `signing_key_id`, `attestation_id`)
  - `packages/uniskill/src/uniskill/contracts/evidence.py` (`trust_assessments`, `trust_invalidation_events`)
  - `packages/uniskill/src/uniskill/cli.py` (`uniskill trust inspect/explain/verify/history`)

## Certification Gates (`G0`–`G11`)
- `TR-I01..TR-I12` invariants enforced (fail-closed, no self-attestation, deterministic replay `input_snapshot_hash`, no score-based bypass, revocation dominance, least privilege).
- `SourceVerificationPort` (`VERIFIED`, `MISMATCH`, `INDETERMINATE`), `normalize_repo_url()`, `EvidenceResolverPort`, `EnvironmentProfile` resource/network limits, and `handle_trust_invalidation()` verified by unit & adversarial tests.
