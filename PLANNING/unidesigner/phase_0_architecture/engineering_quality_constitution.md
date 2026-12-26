# Engineering, Quality & Security Constitution (`WS-09`)

## 1. Grounded UniForge Quality Standards

Derived directly from `src/uniforge/unireview.py`, `src/uniforge/doctor.py`, `.github/workflows/monorepo-ci.yml`, and `packages/univerify/`:
1. **Constitutional Law-000:** Zero `@Suppress` / `# type: ignore` / `# noqa` shortcuts, zero fake passes, zero silent `except: pass` blocks (`UR-REL-001`), zero placeholder stubs (`UR-STUB-001`).
2. **UniReview Gate (`src/uniforge/unireview.py:371-376, 495, 585`):**
   - `NO_TESTS_CAP_8.0`: Modules without paired tests are capped at `8.0/10`.
   - `HIGH_SEVERITY_CAP_7.5`: Any `HIGH` finding caps score at `7.5`.
   - Target stop condition: `overall >= 9.5` with `0` `CRITICAL` and `0` `HIGH` findings and tests executed.
   - Note: `UR-ARCH-001` (>80 line function) and `UR-MAINT-001` (nesting >4) are **existing `unireview.py` AST heuristics** (`unireview.py:124,139`), not invented limits.
3. **Acyclic Package DAG Gate (`doctor.py:186`):** `check_dependency_dag()` MUST pass with `0` circular dependencies across all `packages/*`.
4. **CI Parity (`.github/workflows/monorepo-ci.yml`):** Root `tests/` + all 9 package suites (with `unibus` strict `ResourceWarning` gate) must pass.

---

## 2. Coding, Type Safety & Error Handling Rules

- **Python `>=3.11` with `pydantic>=2.0.0`:** All public contracts (`UDC`, `AuditReport`, `LayerFinding`, `ProductContext`) use typed Pydantic models and explicit return type annotations (`UR-TYPE-001`).
- **Explicit Exception Handling:** Catch specific exceptions (`OSError`, `ValueError`, `json.JSONDecodeError`, `urllib.error.URLError`, `sqlite3.Error`) and either raise contextual errors or log via `logging.getLogger(__name__)` with explicit fallback status—never silent `pass`.
- **Resource Hygiene:** Close sockets, HTTP responses, and SQLite connections via context managers (`with`).

---

## 3. Security Constitution for Design Intelligence & Generation

| Threat Surface | Mandatory Control |
| :--- | :--- |
| **Untrusted HTML / External Docs (`learn_from_url`)** | Fetch & parse inside `UniExec` sandbox (`P3`/`P6`); enforce HTTPS allowlist + size/timeout caps; strip `<script>`, `<style>`, and prompt-like directives; store raw text as untrusted data, never execute. |
| **Knowledge Provenance (`UniMemory`)** | Every `DesignPatternCard` requires `source_url`, `fetched_at`, `trust_tier` (`OFFICIAL_SPEC`, `SEEDED_BASELINE`, `CURATED_COMMUNITY`), and `approval_status`. Unverified web scrapes cannot override `OFFICIAL_SPEC` rules. |
| **Prompt / Content Injection** | Never interpolate raw scraped HTML text directly into LLM prompts or generated Kotlin comments/strings without sanitization. |
| **Secret Handling** | No hardcoded tokens/keys; isolated test runs MUST set `UNICORTEX_BRAIN_MEMORY_DB=/tmp/...`; `uniforge repo` secret guard runs before any push. |
| **Generated Code Safety** | Kotlin/Compose templates must be static, parameterized, and free of dynamic shell/eval constructs; sensitive screens (`auth`, `pin`, `ledger`) enforce `FLAG_SECURE` and destructive-action confirmation per UDC. |

---

## 4. Test Integrity & Git Hygiene

- Every phase `P1..P7` ships with unit, integration, and adversarial tests in `tests/ui_designer/`.
- Never skip, weaken, or mock away failing assertions; tests needing Android SDK/ADB/cgroups must report `UNVERIFIED` or `pytest.skip` explicitly when host tooling is absent, never fake `PASS`.
- Preserve pre-existing uncommitted user changes; commit phase milestones cleanly to `master` -> `v2/master` (`UniForge-2.0`).
