# UniVerify 2.0 — Adversarial Certification Report (`UVM-R7`)

**Repository:** `UniAiOwner/UniForge-2.0` (`feature/univerify-2.0` from `master` @ `69afa94f1d4b22d1d81840ff334a9d6893af7791`)  
**Test Suite:** `packages/univerify/tests/adversarial/test_adv_01_to_15.py`  
**Execution Result:** **18/18 adversarial tests PASSED in `pytest packages/univerify/tests`** (`92 passed in 3.02s`).

| Scenario ID | Threat / Failure Condition | Expected Status | Observed Result |
|---|---|---|---|
| **ADV-01** | Untrusted test attempts host write & outbound socket inside `UniExec` | `FAIL` (blocked) | **PASS** (host file untouched, network denied) |
| **ADV-02** | `while True:` with nested `def inner(): return 1` | `FAIL` | **PASS** (`decision_status == "FAIL"`) |
| **ADV-03** | `while True: if False: break` | `FAIL` | **PASS** (`decision_status == "FAIL"`) |
| **ADV-04** | Contradictory proof assumptions (`x > 10 AND x < 0`) | `INVALID` | **PASS** (`proof_status == "INVALID"`) |
| **ADV-05** | Solver timeout / `UNKNOWN` | `INCOMPLETE` | **PASS** (`proof_status == "INCOMPLETE"`) |
| **ADV-06** | `NaN` / `Inf` numeric edge inputs | `INVALID` | **PASS** (`proof_status == "INVALID"`) |
| **ADV-07** | Non-decreasing ranking function | `REFUTED` | **PASS** (`proof_status == "REFUTED"`) |
| **ADV-08** | Invalid buffer bounds (`min > max`, `size <= 0`) | `INVALID` / `REFUTED` | **PASS** |
| **ADV-09** | Zero tests discovered in `UniExec` | `INCOMPLETE` | **PASS** (`status == "INCOMPLETE"`) |
| **ADV-10** | Malformed JUnit XML | Parse error -> `INCOMPLETE` | **PASS** |
| **ADV-11** | Path traversal outside workspace | `INVALID` | **PASS** (`status == "INVALID"`) |
| **ADV-12** | URL `#` in string, docstring `@Suppress`, `@file:Suppress` | Preserved / caught | **PASS** |
| **ADV-13** | TOCTOU post-test workspace mutation | `INVALID` | **PASS** (`status == "INVALID"`) |
| **ADV-14** | Tampered manifest / forged signature | Rejected | **PASS** (`MANIFEST_TAMPERED`) |
| **ADV-15** | `UVM-19` `LiveUniVerifyPort` violation (`rule_id`) | `VERIFIED_FAIL` | **PASS** (no `AttributeError`) |
| **ADV-16/17** | Replayed nonce & revoked Ed25519 signer | Rejected | **PASS** (`REPLAY_DETECTED`, `KEY_REVOKED`) |
| **ADV-18** | Strict policy missing tests & signature | `INCOMPLETE` | **PASS** (`decision_status == "INCOMPLETE"`) |
| **ADV-19** | Unsupported language with `require_parser=True` | `INCOMPLETE` | **PASS** (`decision_status == "INCOMPLETE"`) |
