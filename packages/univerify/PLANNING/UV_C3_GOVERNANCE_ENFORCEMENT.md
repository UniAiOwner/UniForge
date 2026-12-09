# UV-C3 Governance Enforcement Mapping (`UV-C3.4`)

Implemented in `packages/unigov/src/unigov/verification_policy.py`:
- `map_decision_to_governance_action(decision, *, authorized=True, policy_allows=True)`:
  - `PASS` -> `ALLOW` only when `authorized and policy_allows`, else `DENY` (`C3-ADV-19`).
  - `FAIL` -> `DENY` (`C3-ADV-16`).
  - `INCOMPLETE` -> `HOLD` (`C3-ADV-17`).
  - `INVALID` -> `ESCALATE` (`C3-ADV-18`).
  - Unknown decisions raise `ValueError` (`C3-ADV-05`).
- `validate_univerify_response` rejects missing digests on `PASS`, untrusted verifiers, and `task_id` mismatches (`C3-ADV-04`).
