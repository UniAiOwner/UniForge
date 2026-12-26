# E06 Controlled Design Evolution Governance

- **Module:** `src/uniforge/ui_designer/intelligence/evolution.py` (`DesignEvolutionEngine`)
- **Controls:** Creates `DRAFT` `EvolutionProposal`s from confirmed P2 static findings or structured feedback. Rejects `UNVERIFIED` runtime claims (`requires_runtime_proof=True` when `runtime_overall_status == UNVERIFIED`), blocks promotion if `tests_passed=False` or `decision.approved=False`, and supports `rollback_proposal()`.
