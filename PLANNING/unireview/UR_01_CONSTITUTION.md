# UR-01 — UniReview Constitution & Deterministic Scoring Specification

**Status:** LOCKED (Phase 1: `UR-01` .. `UR-03`)  
**Branch:** `feature/unireview`  
**Owner Principle:** Quality (`UniReview`) != Correctness (`UniVerify`). `UniReview` measures engineering quality (`1.0–10.0`) using deterministic evidence first and bounded anti-score-gaming caps, without duplicating `UniVerify` parsers.

---

## 1. Ten Weighted Quality Dimensions (Total = 100%)

| # | Dimension Key | Weight | Deterministic Signals | Bounded / Contextual Signals |
|---|---|---|---|---|
| 1 | `correctness_logic` | **15%** | `UniVerify` AST/PSI parseability, syntax validity, `STUB-001` (`NotImplementedError`) | Empty handlers (`WIRE-001/002`), placeholder stubs |
| 2 | `architecture_design` | **15%** | Function length (`<= 80` lines), cyclomatic/branch complexity, nesting depth (`<= 4`) | Cross-file import coupling & layer separation |
| 3 | `security` | **15%** | `UniVerify` `LayeredStaticAnalyzer` security/Law-000 findings (`eval`/`exec`, secrets, `@Suppress`) | Input validation & path/subprocess safety |
| 4 | `reliability_error_handling` | **10%** | Bare `except:` / silent `except Exception: pass`, unchecked error swallowing | Explicit error propagation & boundary guards |
| 5 | `maintainability_readability` | **10%** | Average function size, deep nesting, duplicate/dead-code indicators | Clear naming & shallow early returns |
| 6 | `performance_efficiency` | **10%** | Static anti-patterns (e.g. nested loops, unbounded reads without streaming) | Marked `heuristic` / capped if no profiler data |
| 7 | `testability_coverage` | **10%** | Presence of unit/integration tests, `TEST-001`, test-to-source ratio | Function modularity & side-effect isolation |
| 8 | `type_safety_standards` | **5%** | Python parameter/return type annotations, zero `# type: ignore` / `@ts-ignore` | Strict contract typing |
| 9 | `dependency_resource_mgmt` | **5%** | `open()` without `with`, unclosed resource patterns, clean imports | Dependency hygiene |
| 10 | `documentation_contracts` | **5%** | Module and public function/class docstrings | Contract & edge-case clarity |

---

## 2. Anti-Score-Gaming & Hard Ceiling Rules

1. **Critical Security / Law-000 Hard Cap:** Any `CRITICAL` security or `LAW-000` finding caps overall score at **`<= 4.0`**.
2. **Missing Test Evidence Cap:** If no tests exist for the evaluated scope, `testability_coverage` is capped at **`<= 3.0`** and overall score is capped at **`<= 8.0`** (9.9–10 impossible without tests).
3. **Parse / Syntax Failure Cap:** If `UniVerify` reports syntax/parse failure (`INCOMPLETE` / `SYNTAX_ERROR`), `correctness_logic` is capped at **`<= 2.0`** and overall score at **`<= 4.5`**.
4. **Unsupported Language Disclosure:** Unsupported extensions or unavailable external parsers lower `evidence_coverage` and `review_confidence` and are recorded in `limitations`.
5. **9.5+ Stop Condition (Anti-Cosmetic-Churn):** Scores `>= 9.5` with zero `CRITICAL`/`HIGH` findings trigger `stop_recommended = True`. Further edits solely to chase `9.9–10` via redundant wrappers or boilerplate docstrings are prohibited.

---

## 3. UniForge Code Quality Index (`UQI`) Separation

- **File Score (`UniReviewFileReport`):** Individual file quality, line-referenced findings, dimension breakdown, confidence, and prioritized improvement plan.
- **Package UQI (`PackageUQI`):** Weighted/mean quality across files in a package/directory + architectural consistency notes.
- **Repository UQI (`UniReviewRepoReport`):** Overall repository UQI, separate from any single high-scoring file.
