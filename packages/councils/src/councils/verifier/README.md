# `councils.verifier`

Adversarial Proof-of-Concept (PoC) sandbox verification for separating reproducible findings from theoretical false positives.

## Files

- [`__init__.py`](__init__.py) — Exports `SandboxPocVerifier`.
- [`poc_sandbox.py`](poc_sandbox.py) — Implements `SandboxPocVerifier`.

## Behavior & Invariants ([`poc_sandbox.py`](poc_sandbox.py))

`SandboxPocVerifier(timeout_seconds=10)` initializes `uniexec.runtime.build_default_compat_engine(allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL")` when `uniexec` is importable.

`verify_poc(rule_id: str, poc_script: str) -> PocVerificationResult`:
- **Fail-Closed Without Sandbox**: If `uniexec` is unavailable (`self._engine is None`), returns `reproducible=False`, `sandbox_used=False`, `exit_code=1`, and `"FAIL-CLOSED: UniExec Bubblewrap sandbox unavailable; PoC cannot be verified."`.
- **Empty Script Rejection**: Rejects blank `poc_script` with `reproducible=False` and `"Empty PoC script rejected."`.
- **Sandboxed Execution**: Executes `poc_script` in `UniExec`; `reproducible=True` only when `exec_res.status == "SUCCESS"`. Captures up to 1,000 characters of `stdout`/`stderr`/`error` in `evidence` along with `duration_ms`.
