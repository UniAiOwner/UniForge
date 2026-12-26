# P2 Evidence Model Specification

- **Finding Schema (`LayerFinding` in `core/models.py`):** Includes all P0 mandatory fields (`layer_id`, `status`, `tool`, `file_path`, `line`, `severity`, `evidence`, `remediation`) plus `finding_id`, `rule_id`, `check_id`, `static_status`, `runtime_status`, `evidence_type`, `confidence`, `source_hash`, and `limitations`.
- **Source Hashing:** Every supported file (`.kt`, `.xml`, `.json`, `.yaml`, `.yml`) is hashed with SHA-256 (`[:16]`) during `_SourceCorpus._scan()`, and a deterministic `source_tree_hash` is computed in sorted relative-path order.
- **Static/Runtime Separation:** `LayerFinding.runtime_status` and `LayerAuditResult.runtime_status` default to `LayerStatus.UNVERIFIED` (except `NOT_APPLICABLE` when excluded by UDC). Static PASS never mutates `runtime_status`.
