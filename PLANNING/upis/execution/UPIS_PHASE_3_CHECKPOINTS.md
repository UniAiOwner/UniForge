# UPIS Phase 3 Checkpoints

## Checkpoint 0 — Initial Repository Inspection
- Branch: `feature/univerify-2.0`; baseline `57 passed in 3.01s`; Phase 1, Phase 2, and user `univerify` changes preserved.

## Checkpoint 1 — Migration v9 Schema (`db.py`)
- Added `_migration_v9_upis_phase3_proposals`: `knowledge_proposals`, `proposal_operations`, `approval_records` (schema check enforces `actor_type IN ('human','governor','founder')`), `proposal_lifecycle_events`.

## Checkpoint 2 — Workstream B: Plan Comparison Engine (`comparison.py`)
- Created `PlanComparator` with deterministic `ADDITION`, `EXTENSION`, `REPLACEMENT`, `SUPERSESSION`, `CONFLICT` (`AUTHORITY_VIOLATION`, `CONTRADICTORY_REQUIREMENT`, `REINTRODUCED_SUPERSEDED`, `EXPLICIT_CONFLICT`), and `UNRESOLVED` classifications, bitemporal `as_of` queries, and 8-question proposal explanations.
- Fixed `_assess_ambiguity` in `extractor.py` so crisp 2–3 word technical statements are not falsely flagged as ambiguous unless empty or containing vague markers.

## Checkpoint 3 — Workstreams A & C: Proposal Lifecycle & Atomic Integration (`proposals.py`)
- Implemented `KnowledgeProposalManager` with strict centralized FSM (`ALLOWED_PROPOSAL_TRANSITIONS`), human-only approval gate, transactional `integrate_proposal()`, fault-injection support, stale revision/hash checks, and separable idempotent `index_integrated_proposal()`.
- Fixed `index_integrated_proposal()` to retire FTS entries for replaced/extended cross-source `existing_knowledge_id`s as well as superseded target IDs.

## Checkpoint 4 — Phase 3 Verification & Audit
- `ruff check packages/unimemory` -> `All checks passed!`
- `pytest packages/unimemory/tests -v --tb=short` -> `61 passed in 4.06s`
- `pytest packages/unigov/tests -q --tb=short` -> `244 passed in 36.94s`
