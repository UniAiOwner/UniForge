# UPIS Phase 9 Auto-Resume Reliability Report (Stage 2)

**Date:** 2026-12-09  
**Target Modules:** `src/uniforge/resume.py`, `src/uniforge/cli.py`  
**Test Suite:** `tests/test_phase9_auto_resume_adversarial.py` (`3 passed`)

---

## 1. Hardening Delivered
- **Atomic Persistence (`_atomic_write_json`):** Writes to PID-scoped sibling temp file, calls `flush()` + `os.fsync()`, and swaps via `os.replace()`. Orphan `.tmp` files from interrupted writes are ignored.
- **Schema & Cursor Validation:** Enforces `schema_version in {"1.0"}`, non-empty `task_id`, valid status, zero overlap across `completed_steps` / `current_step` / `pending_steps`, and non-empty resume step when active.
- **Fail-Closed Ambiguous State:** Malformed/corrupted JSON (`CORRUPTED_CHECKPOINT`) or invalid/inconsistent cursor (`INVALID_CHECKPOINT`) sets `ambiguous=True`, `has_active_checkpoint=False`, `resume_from_step=None`, and exits with code `2` on `uniforge resume --json` without guessing.
- **Stale Workspace & Git Drift Detection:** `save_checkpoint()` records SHA-256 `file_hashes` for `touched_files`; `analyze_and_resume()` detects modified (`modified_files`), deleted (`deleted_files`), and dirty Git files (`git_dirty_files`) idempotently without touching `.unigov/state.db` or `~/.unicortex/brain_memory.db`.
