# P2 Static Audit Engine Design

- **Module:** `src/uniforge/ui_designer/verification/layer_audit.py` (`LayerAuditEngine`, `_SourceCorpus`)
- **Discovery:** Deterministic `sorted(root.rglob("*"))`; skips `.git`, `.gradle`, `build`, `.idea`, `.venv`, `venv`, `node_modules`, `__pycache__`; rejects external symlinks (`not resolved.is_relative_to(root)`); enforces `1_048_576` byte max file size; records `unsupported_files` and `unreadable_files`.
- **Execution:** Validates UDC v1.0 first, computes token contrast + Kotlin accessibility once, then dispatches across `L01..L14` in canonical order and formats via `artifacts/audit_report.py`.
