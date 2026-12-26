# UniVerify 2.0 — Threat Model (`UVM-R0`)

**Repository:** `UniAiOwner/UniForge-2.0` (`69afa94f1d4b22d1d81840ff334a9d6893af7791`)  
**Scope:** Malicious source code, malicious test suites, execution isolation, formal proof integrity, and evidence tampering.

---

## 1. Assets to Protect

1. **Certification Integrity (`PASS | FAIL | INCOMPLETE | INVALID`):** Downstream callers (`UniGov`, `UniSkill`, `Triad`) rely on UniVerify decisions to authorize code changes or task completion.
2. **Host Integrity & Confidentiality:** Host filesystem, credentials, environment variables, SSH keys, and network during Level 4 test execution.
3. **Formal Proof Soundness:** Mathematical guarantees claimed by Z3 must correspond to the actual code semantics under explicit assumptions.
4. **Evidence & Audit Trail:** Verification artifacts, digests, and manifests used for independent reproduction.

---

## 2. Threat Actors & Attack Surfaces

| Actor | Capabilities | Primary Goal |
|---|---|---|
| **T1: Malicious / Compromised Agent Output** | Generates arbitrary Python/Kotlin/TS code, comments, patches, and test files submitted to `Gatekeeper` or `scan-project`. | Trick UniVerify into emitting `RATIFIED`/`PASS` for unsafe, non-terminating, or shortcut-ridden code. |
| **T2: Malicious Test Suite / Build Script** | Supplies `test_path` / `pytest` fixtures / `conftest.py` / `pyproject.toml` executed by `TestRunner`. | Execute arbitrary OS commands on host, exfiltrate secrets, escape workspace, or forge `0 failed` / `exit_code=0` output. |
| **T3: Evidence / Artifact Tamperer** | Modifies source files after testing (TOCTOU) or alters serialized `GateResult` JSON / manifest fields. | Reuse a prior `PASS` certificate for modified or unverified code. |
| **T4: Parser / Unicode Obfuscator** | Uses homoglyphs, comments, string literals, nested functions, or unsupported languages. | Evade regex-only invariant rules or cause false positives/negatives. |

---

## 3. Concrete Threat Scenarios & Current Vulnerability Status

| Threat ID | Scenario | Current Baseline Status | Target Mitigation |
|---|---|---|---|
| **TM-01: Arbitrary Host Code Execution via Tests** | `conftest.py` or test module executes `os.system(...)`, reads `~/.ssh`, or opens outbound sockets when `TestRunner.run_pytest()` runs. | **VULNERABLE (`UVM-03`)** — `TestRunner` runs `subprocess.run` directly on host. | **UVM-R2:** Route all execution through `UniExec` (`LinuxBubblewrapBackend` + cgroups + no-net + ro/scratch fs); deny host fallback. |
| **TM-02: False Formal Loop Proof Bypass** | Code contains `while True: def inner(): return 1` or `while x > 0: x += 1` (comment mentions `while`). | **VULNERABLE (`UVM-01`, `UVM-02`)** — `Gatekeeper` + `Z3` emit `PROVEN` and `RATIFIED`. | **UVM-R1:** Explicit ranking-function / transition-relation obligations; `SAT` on violation = `REFUTED`; `UNKNOWN` = `INCOMPLETE`. |
| **TM-03: Zero-Test / Collection-Error Silent Pass** | `test_path` matches 0 tests (`--version` or empty test dir) or fails during pytest collection (`1 error`, `0 failed`). | **VULNERABLE (`UVM-06`)** — `run_pytest` returns `passed=True` on 0 tests; `Gatekeeper` reports `"0 failure(s)"`. | **UVM-R2 + UVM-R5:** 0 tests discovered or collection error -> `INCOMPLETE` or `FAIL`, never `PASS`. |
| **TM-04: Post-Test Artifact Mutation (TOCTOU)** | Code is modified after `TestRunner` runs, or `GateResult` is replayed against a different file revision. | **VULNERABLE (`UVM-09`)** — `GateResult` has zero SHA-256 or git SHA bindings. | **UVM-R4:** Compute & bind SHA-256 of original, tested, and final artifacts + commit SHA + HMAC attestation. |
| **TM-05: Regex / Comment / String Evasion** | Put `@Suppress("all")` in docstring (false positive), `eval()` in string literal, or `# TODO` in Python `return True` / `@file:Suppress` in Kotlin (false negative). | **VULNERABLE (`UVM-07`)** — Regexes run without language-aware AST/tokenization. | **UVM-R3:** Layered Lexical + Language AST/PSI + Semantic rules; explicit `unsupported_language` finding. |
| **TM-06: Path Traversal & Symlink Escape in `scan_project` / `verify_file`** | Symlinks pointing outside workspace root (`../../etc/passwd`) or unreadable files silently skipped (`except Exception: pass`). | **VULNERABLE (`UVM-04`)** — `os.walk` / `Path.read_text` lacks root confinement and fails open on exceptions. | **UVM-R3 + UVM-R5:** Canonicalize paths, reject symlink escapes outside workspace root, fail-closed (`INCOMPLETE`/`INVALID`) on unreadable files. |
| **TM-07: Solver Timeout / `Z3Exception` DoS or Misclassification** | Complex SMT query hits timeout (`unknown`) or `NaN`/`Inf` triggers `Z3Exception`. | **VULNERABLE (`UVM-01`, `UVM-15`)** — No solver timeout contract; `NaN` raises unhandled exception. | **UVM-R1:** Explicit solver timeout (`t` ms), catch `Z3Exception` -> `INVALID`/`INCOMPLETE`, never `PROVEN`. |
| **TM-08: Self-Certification / Circular Trust** | Individual sub-module fabricates L1/L3 `passed=True` (like `verify_loop_safety` at `gatekeeper.py:137-175`). | **VULNERABLE (`UVM-17`)** — Direct Z3 helpers fabricate L1/L3 pass results. | **UVM-R5:** Only Decision Engine issues `PASS`; skipped levels must be recorded as unverified (`INCOMPLETE` if policy requires them). |
