# Findings Root Cause Register (`UF-REM-S0-T2`)

Revalidated against local `master` (`e28efcb` + current working tree):

| ID | Title | Severity | Verified Evidence on Current HEAD | Target Stage | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **F-01** | Master CI `numpy` Dependency Missing | **P0 Critical** | `grep -n numpy pyproject.toml` -> missing; P11/P12 modules import `numpy` | Stage 1 (`UF-REM-S1`) | `FAILED` (Open) |
| **F-02** | P12 Synthetic Visual Feedback | **P1 High** | `src/uniforge/ui_designer/autonomous/visual_feedback.py:8,39,52` uses `ImageDraw.Draw` synthetic preview | Stage 8 (`UF-REM-S8`) | `IMPLEMENTED` (Synthetic only; real APK pending) |
| **F-03** | UniGov Sentinel Fail-Open Path | **P1 High** | `packages/unigov/src/unigov/sentinel.py:108-109` catches `except Exception: return violations` | Stage 2 (`UF-REM-S2`) | `FAILED` (Open) |
| **F-04** | Process-Local Integration Idempotency | **P1 High** | `src/uniforge/ui_designer/integrations/orchestrator.py:29` uses in-memory `self._idempotency_cache: Dict[...]` | Stage 7 (`UF-REM-S7`) | `FAILED` (Open) |
| **F-05** | Triad & Deliberation Test Coverage | **P1 High** | `v2/master` (`528eba5`) had 0 tests; local `master` has 1 test file each (`triad`: 1, `deliberation`: 1) — still insufficient for runtime/adversarial assurance | Stage 6 (`UF-REM-S6`), referenced in Stage 7 | `PARTIAL` (Open) |
| **F-06** | Stale Certification Baseline | **P1 High** | `UNIFORGE_SYSTEM_CERTIFICATION.md:6` cites `c80a58ea10146a25fb7158a682b84c95113f7633` while local `HEAD` is `e28efcb` | Stage 7 (`UF-REM-S7`) | `FAILED` (Open) |
