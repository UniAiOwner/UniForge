# UniVerify 2.0 — Master Remediation & Engineering Specification

**Document ID:** `UVM-R0-SPEC-001`  
**Repository:** `UniAiOwner/UniForge-2.0`  
**Baseline Branch & Commit:** `master` @ `69afa94f1d4b22d1d81840ff334a9d6893af7791`  
**Target Package:** `packages/univerify/`  
**Campaign Mode:** Incremental Hardening · Fail-Closed · Evidence-Driven  

---

## 1. Mission & Constitutional Principle

UniVerify 2.0 is the **independent technical verification and evidence authority** inside UniForge 2.0. Its mandate is not to report that code "looks reasonable," but to produce **reproducible, tamper-evident, fail-closed verification evidence** answering:

1. **Scope:** What exact artifact (by SHA-256 digest and repository revision) was verified?
2. **Rules:** Which policy version, scanner version, and invariants were applied?
3. **Formal Proofs:** Which mathematical properties were formally proven under explicit assumptions and solver configuration?
4. **Empirical Execution:** Which tests were actually executed inside an isolated UniExec boundary, and with what structured results?
5. **Security Boundaries:** Which threats, execution limits, and trust boundaries were evaluated?
6. **Decision:** What deterministic decision (`PASS | FAIL | INCOMPLETE | INVALID`) follows from the collected evidence?
7. **Reproducibility:** Can an independent verifier reproduce the exact same decision from the evidence manifest?

**Constitutional Principle:** *No evidence, no certification. Missing, unparsed, timed-out, or `UNKNOWN` evidence must never produce `PASS`.*

---

## 2. Target Architecture

```
UniVerify API / Verification Orchestrator
  ├── Static Analysis Engine       (Lexical -> Language AST/PSI -> Semantic Rules -> Normalized Findings)
  ├── Formal Proof Engine          (Explicit Proof Obligations -> Z3 Solver -> SAT/UNSAT/UNKNOWN Contract)
  ├── Empirical Test Engine        (UniExec Adapter -> Isolated Sandbox -> Structured JUnit/JSON Results)
  ├── Security Analysis Engine     (Threats, Dependencies, Execution Policy)
  ├── Evidence & Provenance Engine (SHA-256 Artifact Identity, Canonical Manifest, Attestation)
  └── Decision Engine              (Deterministic Policy Evaluation: PASS | FAIL | INCOMPLETE | INVALID)
        ├── Consumers: UniGov (Governance Authority), UniSkill (Skill Lifecycle), Triad, Deliberation
        └── Events:    UniBus (Authenticated Lifecycle Events)
```

**Architectural Separation Rule:** Individual engines produce findings and evidence; only the **Decision Engine** evaluates them against policy. No engine can self-certify or grant `PASS` independently.

---

## 3. Staged Workstream Sequence & Dependencies

| Stage | Workstream | Priority | Target | Gate / Dependency |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 0** | **UVM-R0: Baseline, Threat Model & Constitution** | P0 | `packages/univerify/PLANNING/*` | Read-only baseline; must be reviewed before any code change |
| **Stage 1** | **UVM-R1: Formal Proof Engine** | P0 | `z3_prover.py` -> `formal/` | Depends on UVM-R0 approval |
| **Stage 2** | **UVM-R2: UniExec-Backed Execution Engine** | P0 | `test_runner.py` -> `execution/uniexec_adapter.py` | Depends on UVM-R0 + `UniExec` adapter contract |
| **Stage 3** | **UVM-R3: Layered Static Analysis Engine** | P0 | `invariants.py` -> `analysis/` | Depends on UVM-R0 |
| **Stage 4** | **UVM-R4 + UVM-R5: Evidence, Provenance & Decision Engine** | P0 | `evidence/`, `gatekeeper.py`, `models.py` | Depends on UVM-R1, R2, R3 output contracts |
| **Stage 5** | **UVM-R6: UniGov, UniExec, UniSkill & UniBus Integration** | P1 | `integrations/`, `cli.py` | Depends on UVM-R4 + UVM-R5 |
| **Stage 6** | **UVM-R7: Adversarial Certification & Regression** | P1 | `tests/adversarial/`, `tests/regression/` | Final independent certification gate |

---

## 4. Non-Negotiable Technical Contracts

### 4.1 Formal Proof Contract (UVM-R1 — Refined Post-Review)
- **Step 1 — Obligation & Expression Validation:** Validate obligation structure, types, and expressions; malformed or unsupported expressions return `INVALID` or `INCOMPLETE` (never `PROVEN`).
- **Step 2 — Assumption Consistency Check:** Check satisfiability of assumptions $A$.
  - **Empty assumptions ($A = \emptyset$):** Permitted for genuinely unconditional properties (consistency, not non-emptiness, is required).
  - **Contradictory assumptions ($A$ is `UNSAT`):** Return `INVALID` (explicitly classified as vacuous-proof rejection — **never `PROVEN`**).
- **Step 3 — Violation Query ($A \land \neg P$):** Only when $A$ is `SAT`:
  - `UNSAT` -> `PROVEN` (property $P$ holds under consistent assumptions $A$).
  - `SAT` -> `REFUTED` (extract and preserve concrete counterexample model).
  - `UNKNOWN` or solver timeout -> `INCOMPLETE` (never `PROVEN`).
- **Supported Formal Domain & Source-to-Proof Traceability:**
  - UniVerify records: `source_artifact_digest` (SHA-256) -> `extracted_model` / `model_digest` -> `ProofObligation` (`initial_state`, `transition_relation`, `assumptions`, `property`, `invariants`) -> `solver_configuration` (solver version, `timeout_ms`) -> normalized `SolverOutcome` + `ProofStatus`.
  - **Distinction:** UniVerify explicitly distinguishes (a) *mathematical proof of an explicitly supplied transition/arithmetic model* from (b) *validated source-to-model translation* and (c) *source-level verification*. When source-to-model equivalence is not established (e.g., arbitrary Python/Kotlin/TS loops), UniVerify reports `INCOMPLETE` and never claims source-level termination is proven.
  - Supported loop termination domain: explicit well-founded natural-number ranking functions ($R \ge 0$ on initial/reachable states, $R(\text{next}) < R(\text{current})$ on every modeled transition).

### 4.2 Isolated Execution Contract (UVM-R2)
- All untrusted test execution must route through `UniExec` (`uniexec_adapter.py`).
- Implicit host fallback (`subprocess.run` on host) is **strictly forbidden (`DENY`)**.
- `UniExec` unavailable or sandbox init failure -> `INCOMPLETE`.
- Timeout or crash -> `FAIL`.
- Zero tests discovered or unparseable test output -> `INCOMPLETE` (never `PASS`).

### 4.3 Layered Static Analysis Contract (UVM-R3)
- **Layer A:** Lexical scanning (fast secret/pattern detection).
- **Layer B:** Language adapters (Python `ast`, TS/JS AST, Kotlin PSI/compiler where available, explicit `unsupported_language` signaling).
- **Layer C:** Semantic rules (Law ACC-001 currency types, Law-000 `@Suppress` / fake pass, unsafe exec, `LAW-TEST-001` test quality).
- **Layer D:** Normalized findings (`rule_id`, `severity`, `file_path`, `line_range`, `language`, `evidence`, `confidence`, `scanner_version`, `policy_version`).

### 4.4 Evidence, Attestation & Decision Contract (UVM-R4 & UVM-R5)
- Replace binary `RATIFIED/REJECTED` with `PASS | FAIL | INCOMPLETE | INVALID` (preserving backward-compatible mapping only where explicitly documented during migration).
- Bind every verification decision to SHA-256 digests of the original, tested, and final artifacts, repository commit SHA, policy version, verifier version, and timestamp.
- **Attestation & Signing Lifecycle (Asymmetric Design for Independent Verification):**
  - *HMAC limitation:* Shared-secret HMAC allows any verifier holding the secret to forge evidence; therefore HMAC must **not** be described as a non-forgeable independent signature.
  - *Target asymmetric design:* Signing authority belongs strictly to the UniVerify Evidence Signer holding an Ed25519/ECDSA private key (never embedded in source or shared with consumers); independent consumers (`UniGov`, external auditors) verify using the pinned public key + canonical JSON serialization (RFC 8785 / sorted-key UTF-8).
  - *Key lifecycle & replay protection:* Key ID (`kid`), `not_before`/`expires_at` rotation windows, revocation list check, unique `evidence_id` nonce + `commit_sha` + `artifact_sha256` binding, and strict separation between evidence generation and `UniGov` authorization.

---

## 5. Production-Readiness Checklist (`0/9` -> `9/9`)

| ID | Capability | Verification Procedure | Expected Evidence | Pass Criteria | Failure Criteria |
|---|---|---|---|---|---|
| **PRC-01** | Proof soundness | Run UVM-R1 unit & adversarial proof tests | `Z3ProofResult` + obligation digests | Zero false `PROVEN`; contradictory $A$ -> `INVALID`; `UNKNOWN` -> `INCOMPLETE` | Any vacuous proof or `UNKNOWN` -> `PROVEN` |
| **PRC-02** | Execution isolation | Run UVM-R2 `UniExec` adapter tests | `UniExec` `ExecutionResult` + audit trail | All untrusted tests execute in `UniExec`; host fallback denied | Host `subprocess.run` fallback or network leak |
| **PRC-03** | Static analysis accuracy | Run UVM-R3 AST/lexical/semantic tests | Normalized findings with `rule_id` | Comments/strings ignored accurately; unsupported langs flagged | Regex false positives/negatives on AST constructs |
| **PRC-04** | Evidence integrity | Run UVM-R4 manifest & signature tests | Canonical `EvidenceManifest` + signature | Post-test artifact tamper detected; signature verifies | Tampered artifact or forged manifest yields `PASS` |
| **PRC-05** | Decision correctness | Run UVM-R5 policy evaluation tests | `GateResult` v2 (`PASS\|FAIL\|INCOMPLETE\|INVALID`) | Missing/0-test/unknown evidence -> `INCOMPLETE` | Any incomplete/skipped check yields `PASS` |
| **PRC-06** | Governance integration | Run UVM-R6 `UniGov` + `UniBus` tests | Authenticated report + signed bus event | `UniGov` consumes scoped report; no circular trust | `UniGov` bypasses `UniVerify` or mutates state |
| **PRC-07** | Reproducibility | Re-run verification from manifest inputs | Identical decision & digest hash | Independent re-run matches decision & obligation digest | Non-deterministic decision on identical inputs |
| **PRC-08** | Backward compatibility | Run `UniExec`, `UniGov`, `UniWatch`, `UniSkill`, `Triad`, `Deliberation` tests | Consumer test outputs | All existing public contracts pass without crash | `AttributeError` (e.g. `UVM-19`) or broken signature |
| **PRC-09** | Adversarial validation | Run full 15-scenario `UVM-R7` suite | Adversarial test report (`15/15`) | All 15 scenarios produce exact expected non-`PASS` verdict | Any adversarial bypass returns `PASS` |

---

## 5. GitHub & Governance Controls

- Working branch for implementation: `feature/univerify-2.0` (`master` protected; zero direct commits).
- One logical workstream per atomic PR.
- No unreviewed dependency upgrades; `z3-solver` must be explicitly declared in `pyproject.toml`.
- No deleting existing supported behavior without explicit migration.
- Independent verification required: `UVM-R7` adversarial suite must pass before production readiness (`0/9` checklist -> `9/9`).
