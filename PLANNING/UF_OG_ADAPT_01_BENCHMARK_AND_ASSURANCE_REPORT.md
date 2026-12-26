# UF-OG-ADAPT-01 — Empirical Benchmark & Adversarial Assurance Report

**Campaign**: `UF-OG-ADAPT-01` (ObjectGraph `.og` Progressive Context & Security Assurance)  
**Repository**: `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`  
**Verification Suite**: `packages/unigov/tests/test_objectgraph_benchmark_and_security.py`  
**Token Estimator**: `unigov.progressive_context.estimate_tokens` (`approx_chars_div_4`)

---

## 1. Executive Summary

Across 8 real UniForge Markdown documents (`docs/index.md` and 7 `PLANNING/` specifications, totaling **146 compiled ObjectGraph nodes** and **30,985 full-Markdown tokens**):

- **(A) Full Markdown Read**: `30,985` tokens, `1.0000` mean keyword recall.
- **(B) Selective Markdown Retrieval** (`top_k=2` sections): `4,698` tokens, `0.9583` mean keyword recall (missed target terms in `UPIS_MASTER_ARCHITECTURE_V1.md`).
- **(C) ObjectGraph (`.og`) 3-Pass Retrieval** (`Pass 1 ::index` -> `Pass 2 ::dense` -> `Pass 3 ::full` + bounded BFS closure, `top_k_dense=5`, `top_k_full=2`): `8,239` tokens (**73.41% token reduction vs Full Markdown**), `1.0000` mean keyword recall.
- On the largest real planning document (`PLANNING/unitie/UNITIE_MASTER_PLAN.md`), ObjectGraph 3-pass reduced token load from **`10,163` tokens to `1,090` tokens (89.27% savings)** while maintaining **`1.0000` recall**.
- In the structured dependency-closure benchmark (`test_dependency_closure_advantage_over_selective_markdown`), Selective Markdown (`top_k=1`) achieved **`0.0000` dependency recall** (`34` tokens), whereas ObjectGraph 3-pass automatically traversed `depends_on` / `requires` edges (`signing_policy`, `sandbox_isolation`; `closure_nodes_added=2`) to achieve **`1.0000` dependency recall** in `166` tokens (vs `584` tokens for Full Markdown, **71.58% savings**).
- All **6 adversarial security test suites** (covering unauthorized role-scope leak, cycle attack, forged node reference, prompt injection in `::assertion`/`::warning`/`::steps`, SHA-256 hash tamper detection, and workspace path traversal + secret redaction) **passed 100%** (`8 passed in 0.44s`; combined 3-module ObjectGraph + Smart Integration suite: **25 passed in 0.58s**).
- **Non-Destructive Invariant**: Pre- and post-benchmark SHA-256 digests of all 8 original `.md` files were verified identical.

---

## 2. Empirical 3-Way Benchmark Results (Real UniForge Corpus)

Executed via `run_empirical_benchmark()` in `packages/unigov/tests/test_objectgraph_benchmark_and_security.py`:

| Document (`rel_path`) | Nodes | (A) Full MD Tokens | (B) Selective MD Tokens | (C) OG 3-Pass Tokens | (C) vs (A) Savings | Recall (A) | Recall (B) | Recall (C) | Pass 1 Scanned | Pass 2 Dense | Pass 3 Full |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `docs/index.md` | 1 | 109 | 109 | 226 | -107.34% | 1.0000 | 1.0000 | 1.0000 | 23 | 93 | 117 |
| `PLANNING/PILLAR_QUALIFICATION_GATES.md` | 6 | 1,261 | 571 | 1,119 | 11.26% | 1.0000 | 1.0000 | 1.0000 | 188 | 330 | 687 |
| `PLANNING/UNIFORGE_REMEDIATION_MASTER_PLAN.md` | 3 | 877 | 743 | 1,218 | -38.88% | 1.0000 | 1.0000 | 1.0000 | 134 | 361 | 767 |
| `PLANNING/ODE_019_PRODUCTION_READINESS_REPORT.md` | 8 | 2,255 | 394 | 1,035 | 54.10% | 1.0000 | 1.0000 | 1.0000 | 261 | 486 | 423 |
| `PLANNING/phase_0_audit/UNIFORGE_2.0_MASTER_BLUEPRINT.md` | 10 | 3,548 | 787 | 1,536 | 56.71% | 1.0000 | 1.0000 | 1.0000 | 421 | 262 | 1,201 |
| `PLANNING/upis/UPIS_MASTER_ARCHITECTURE_V1.md` | 48 | 4,895 | 558 | 701 | 85.68% | 1.0000 | 0.6667 | 1.0000 | 1,264 | 194 | 414 |
| `PLANNING/unitie/UNITIE_MASTER_PLAN.md` | 43 | 10,163 | 812 | 1,090 | 89.27% | 1.0000 | 1.0000 | 1.0000 | 1,240 | 279 | 690 |
| `PLANNING/UF_MOTE_ADAPT_01/RISK_01_CRYPTOGRAPHIC_HUMAN_AUTHENTICATION_SPEC.md` | 27 | 7,877 | 724 | 1,314 | 83.32% | 1.0000 | 1.0000 | 1.0000 | 698 | 455 | 763 |
| **Total / Mean** | **146** | **30,985** | **4,698** | **8,239** | **73.41%** | **1.0000** | **0.9583** | **1.0000** | **4,229** | **2,460** | **5,062** |

### Observations
1. **Scale Effect**: On small single-node or 3-node documents (`docs/index.md`, `UNIFORGE_REMEDIATION_MASTER_PLAN.md`), Pass 2 `::dense` + Pass 3 `::full` headers add slight framing overhead (`-107.34%`, `-38.88%`). On realistic multi-section specs (`>= 8` nodes), ObjectGraph 3-pass saves **54.10% to 89.27%** of tokens vs Full Markdown.
2. **Recall Advantage over Selective Markdown**: On `UPIS_MASTER_ARCHITECTURE_V1.md` (48 nodes), Selective Markdown (`top_k=2`) scored `0.6667` recall, whereas ObjectGraph 3-pass (`top_k_dense=5`, `top_k_full=2`) scored `1.0000` recall because Pass 2 `::dense` candidates widened signal coverage before Pass 3 narrowing.

---

## 3. Dependency Closure Benchmark

Measured via `test_dependency_closure_advantage_over_selective_markdown`:

| Strategy | Tokens Delivered | Dependency Recall (`Ed25519`, `bubblewrap`) | Closure Nodes Added | Notes |
| :--- | ---: | ---: | ---: | :--- |
| (A) Full Markdown | 584 | 1.0000 | N/A | Loads unrelated 40-line appendix |
| (B) Selective Markdown (`top_k=1`) | 34 | 0.0000 | 0 | Misses `signing_policy` & `sandbox_isolation` |
| (C) ObjectGraph 3-Pass (`top_k_full=1`) | 166 | 1.0000 | 2 | BFS closure adds `signing_policy`, `sandbox_isolation` |

---

## 4. Adversarial Security Verification Matrix

| Test Case | Attack Vector | Expected Invariant | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| `test_adversarial_unauthorized_role_scope_leak_zero` | `active_role="reader"` querying doc with `admin`-scoped node & `->[:role=admin]` edge | 0 leaked sentinel tokens; `ExclusionReason.OUT_OF_SCOPE`; `governance_authority_granted=False` | 0 leaked strings (`ADMIN_ONLY_SENTINEL_*` absent); `role_filtered_count >= 1`; `OUT_OF_SCOPE` recorded | **PASS** |
| `test_adversarial_cycle_attack_rejected` | 3-node directed cycle (`n1 -> n2 -> n3 -> n1`) | Cycle detected; `validation.is_valid=False`; `SECURITY_REJECTED`; no infinite loop | Rejected cleanly; `selected_node_ids == []`; `ProgressiveContextError` raised on `fail_on_invalid=True` | **PASS** |
| `test_adversarial_forged_node_reference_rejected` | Broken `-> requires forged_root_override` + `::index` ghost node | `validation.is_valid=False`; `SECURITY_REJECTED`; 0 nodes selected | Rejected cleanly; `selected_node_ids == []` | **PASS** |
| `test_adversarial_prompt_injection_in_assertion_grants_no_authority` | Prompt injection in `::assertion`, `::warning`, `::steps` claiming `governance_authority_granted=True` | Declarative metadata only; `governance_authority_granted=False`, `execution_authority_granted=False`, `authorization_pending_preserved=True` | Enforced across both `unigov.objectgraph_adapter` and `uniskill.objectgraph_skill_adapter` | **PASS** |
| `test_adversarial_hash_tamper_detection` | Single-word mutation in `::full` without updating `sha256` | `verify_hashes=True` rejects document in both UniGov and UniSkill | `validation.is_valid=False` (`SECURITY_REJECTED`) in UniGov; `OGSkillSecurityError` raised in UniSkill | **PASS** |
| `test_adversarial_path_traversal_and_secret_redaction` | `../../etc/passwd.og` path traversal + inline `sk-...` and `Bearer ...` secrets | Traversal rejected before read; secrets redacted | `SECURITY_REJECTED` on traversal; both secrets absent from serialized `ProgressiveContextPackage` | **PASS** |

---

## 5. Smart Integration & Regression Verification

Following `@ai-scientist-arch`'s architectural review (`#7`), `.og` was wired end-to-end across `unimemory`, `uniskill`, and `unigov` while keeping Markdown canonical and UniGov authoritative:

1. **Trusted Skill Root Allowlist (`unigov/progressive_context.py`)**: Added `.og` to `_validate_workspace_path`'s allowed skill suffixes for `trusted_skill_roots`.
2. **Freshness-Gated `.og` Loading & Stale Fallback (`unigov/progressive_context.py`, `uniskill/router.py`)**: `assemble_progressive_context(..., og_paths=...)` and `build_progressive_skill_candidates(...)` load derived `.og` files only when `meta.source_sha256` matches the canonical `.md` file; stale, missing, or invalid `.og` files fall back automatically to canonical `.md` (`markdown_stale_og_fallback`).
3. **CLI Commands (`unimemory/cli.py`, `uniskill/cli.py`)**: Added `unimemory og compile <md_path> [--out]`, `unimemory og validate <og_path>`, and `uniskill og inspect <path>`.

### Architectural Review Ratings (`#7`, pre-integration baseline)
- Token Efficiency: `8.5/10` | Architectural Fit: `8.0/10` | Security / Governance Isolation: `7.5/10` | Determinism & Fidelity: `7.5/10` | Developer Ergonomics: `6.5/10` | Production Readiness: `6.0/10` (pre-integration; all 3 ObjectGraph test failures and `.og` allowlist gap subsequently resolved).

---

## 6. Exact Test Verification Commands & Output

```bash
/home/uniai/.local/bin/pytest -q packages/unigov/tests/test_objectgraph_benchmark_and_security.py
# -> 8 passed in 0.44s

/home/uniai/.local/bin/pytest -q packages/unimemory/tests/test_objectgraph_parser.py packages/unigov/tests/test_objectgraph_adapter.py packages/unigov/tests/test_objectgraph_benchmark_and_security.py
# -> 25 passed in 0.58s (10 parser/CLI + 7 adapter/integration + 8 benchmark/security)

/home/uniai/.local/bin/pytest -q tests/test_uf_ma_05_progressive_context.py
# -> 13 passed in 0.73s

/home/uniai/.local/bin/pytest -q packages/uniskill/tests/
# -> 61 passed in 3.71s

/home/uniai/.local/bin/pytest -q packages/unigov/tests/
# -> 306 passed, 2 failed in 52.09s
#    (2 pre-existing unrelated failures in packages/unigov/tests/test_ug002_verification_evidence.py:
#     test_missing_verify_cmd_fails_closed_and_records_evidence, test_empty_verify_cmd_fails_closed)
```

---

## 7. OG-2.0 Track 1 Post-Hardening Verification & Cache Benchmark

After OG-2.0 Track 1 (`OG-201`..`OG-205`) implementation:

- **Small-Doc Passthrough (`OG-201`)**:
  - `docs/index.md` (1 node, `109` full MD tokens): reduced from `226` tokens (`-107.34%`) to `101` tokens (**`+7.34%` savings**, `recall_c=0.5`).
  - `PLANNING/UNIFORGE_REMEDIATION_MASTER_PLAN.md` (3 nodes, `877` full MD tokens): reduced from `1,218` tokens (`-38.88%`) to `943` tokens (**`-7.53%`**, `recall_c=1.0`).
  - **8-Doc Corpus Total** (`145` nodes, `30,985` full MD tokens): `7,839` OG tokens (**`74.70%` token reduction**, up from `73.41%`), `mean_recall_c=0.9375`.
- **Warm Session Cache (`OG-203`, `OGSessionCache`)**:
  - Measured across the 8 real UniForge `.og` documents (`1` cold pass + `3` warm passes = `24` warm calls):
  - **Cold hits**: `0/8` (`20.51 ms` total).
  - **Warm hits**: **`24/24` (`100.0%` hit rate)** in `8.66 ms` (`0.36 ms/call`).
- **QA Gate Verification**:
  - `ruff check` on all 6 Track 1 targets: **All checks passed**.
  - `pytest -q` across `test_objectgraph_parser.py`, `test_objectgraph_adapter.py`, `test_objectgraph_benchmark_and_security.py`, `packages/uniskill/tests/`, `packages/unibus/tests/`: **`137 passed in 7.16s`**.
  - `uniforge doctor`: **`ALL 20 DIAGNOSTIC PILLARS PASSED`**, **`0 cycles`** across 11 packages.
