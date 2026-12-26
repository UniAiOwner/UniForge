# `univerify.decision`

Centralized, policy-driven decision authority (`UVM-R5`). Sub-engines produce evidence; only `DecisionEvaluator` issues the terminal verification status.

## Modules

| File | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Exports `DecisionEvaluator`, `DecisionStatus`, `VerificationPolicy`, `to_legacy_verdict` |
| [`policy.py`](policy.py) | `DecisionStatus` (`"PASS" \| "FAIL" \| "INCOMPLETE" \| "INVALID"`) and `VerificationPolicy` configuration model (`default-fail-closed`, `policy_version="2026.1"`) |
| [`evaluator.py`](evaluator.py) | `DecisionEvaluator.evaluate(...)` and `to_legacy_verdict(status)` (`"RATIFIED"` iff `"PASS"`, else `"REJECTED"`) |

## Decision Precedence & Invariants

`DecisionEvaluator.evaluate` enforces strict precedence:

**`INVALID > FAIL > INCOMPLETE > PASS`**

- **`INVALID`**: Artifact digest mismatch (`artifact_digest_valid=False`), Level 1 syntax/request error (`static_report.status == "INVALID"`), Level 2 `proof_status == "INVALID"`, Level 4 `l4_run.status == "INVALID"`, or untrusted signer (`attestation.signer_id not in policy.allowed_signers` when `require_signature=True`).
- **`FAIL`**: Critical/high static findings, Level 2 `REFUTED` proofs, Level 3 `is_sound=False` or `total_score < policy.min_artifact_score` (default `0.75`), or Level 4 test failures/errors.
- **`INCOMPLETE`**: Missing mandatory static analysis/artifact score, `INCOMPLETE` parser/proof/test status, `policy.require_tests=True` or `test_requested=True` with `l4_run=None`, or `policy.require_signature=True` with unsigned/missing attestation.
- **`PASS`**: Returned only when `invalid_reasons`, `fail_reasons`, and `incomplete_reasons` are all empty.

## Limitations

- `VerificationPolicy` defaults to `require_tests=False`, `require_parser=False`, and `require_signature=False` for lightweight local checks; strict release/governance callers (such as [`UniGovVerificationAdapter`](../integrations/unigov_adapter.py)) must explicitly enable `require_tests=True` and/or `require_signature=True`.
