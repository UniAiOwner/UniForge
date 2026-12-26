# Antigravity Handoff — UniDesign P5.5 Cross-Platform Parity

**Owner:** Antigravity implementation agent  
**Planning and gate owner:** Codex  
**Project:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniDesign`  
**Scope:** Close the remaining P5.5 fixture-parity gap and reconcile P5.6/P5 evidence. Do not modify UniRetail, UniMed, or another consuming project.

## Current verified baseline (2026-12-24)

- P4 host Compose execution is covered by Robolectric SDK 35. The latest recorded Gradle run: 59 JVM/Robolectric tests passed, 0 failures/errors/skips; Android test sources compiled. Physical-device execution remains deferred.
- Shared-contract generator now emits actual light/dark token values, spacing, radii, typography and catalogue data for TypeScript and Kotlin. Android SDK defaults to the generated catalogue.
- Web SDK: `npm test` 8 passed; `npx tsc --noEmit -p tsconfig.json` passed.
- Python P3/P5/P6 verification: 14 passed. Python rejects all four adversarial proposal fixtures; the Web adapter's fail-closed handoff is tested for each.
- Kotlin parity test currently executes one valid fixture and selected adversarial cases. It does **not** yet establish full same-fixture parity across Python, Kotlin and Web.
- Current P5 decision is CONDITIONAL GO. Do not mark P5 CLOSED until the P5.5 exit criteria below pass and all evidence files agree.

## Required outcome

Prove the same P3 proposal outcomes across the declared Python, Android/Kotlin and Web/TypeScript boundaries using the actual proposal fixture payloads. A test must not inject the expected disposition into an adapter and then count that as validator parity. The Web adapter is currently downstream of validation, so explicitly model that boundary: either add/identify the raw proposal validation contract used by Web, or document that Web consumes an upstream verdict and narrow the P5.5 claim. Do not silently pretend the adapter validates raw proposals.

### Fixture set

Use the proposal fixtures under:

- Valid: `specs/fixtures/valid/proposal_synthetic_valid.json`
- Adversarial: every `specs/fixtures/adversarial/proposal_*.json` file (currently execution-smuggling, host-confirmed spoof, undeclared parameter, and version downgrade).

Read intent and UXM context fixtures where the Python validator requires them. Discover the fixture list from the repository at runtime and assert the expected minimum/count so a newly added adversarial fixture cannot be silently omitted.

### Shared result contract

For every fixture, produce a structured result with at least:

- fixture filename and proposal ID;
- `ACCEPT`, `ACCEPT_WITH_RESTRICTIONS`, `REJECT`, or `NEEDS_CLARIFICATION` disposition;
- fallback level;
- normalized operation count and identifiers when accepted;
- whether user draft/continuity state is preserved on fallback;
- stable finding codes for rejection.

Compare fields that are semantically shared. Document intentional platform differences explicitly; do not weaken security outcomes to make outputs look identical.

## Work sequence

### A. Preflight and ownership

1. Work only inside the UniDesign repository.
2. Inspect `git status --short` and preserve all existing user/agent changes. Do not reset, clean, stash, or overwrite unrelated files.
3. Read `docs/plan/P5_EXECUTION_PLAN.md`, `docs/p5/p5-exit-report.md`, `docs/p5/independent-review.md`, `PLANNING/unidesign_master_dag.json`, `tools/p3_validator.py`, `app/src/main/java/com/unidesign/operator/unicortex/P3PilotProposalValidator.kt`, `sdk/web/src/adapter.ts`, and current tests before editing.
4. State the actual validation boundary for each runtime in a short implementation note before writing code. If a common raw-input validator is absent, implement the smallest compatible boundary needed for these schemas and fixtures; do not create a parallel business rules engine.

### B. Implement parity without shortcuts

1. Make Kotlin consume each raw proposal fixture through a strict input boundary before converting it to typed operations. Unknown fields/properties must fail closed; do not discard them during conversion.
2. Ensure version mismatch, authority-spoof fields, undeclared parameters, and executable-content smuggling reject or safely fall back to L0, matching the Python security outcome.
3. Ensure Web test exercises its real contract. If Web is intentionally only a post-validation adapter, feed it the output of a clearly identified validator boundary and label the test as adapter handoff, not raw-validator parity.
4. Run each listed fixture through every boundary claimed in the final report. Compare dispositions, fallback and continuity. Add a test that fails when fixture coverage shrinks.
5. Keep the generated-contract no-drift and token-value assertions. Do not edit generated files by hand; regenerate from the canonical source.

### C. Verification (run from project root unless noted)

```bash
./gradlew testDebugUnitTest :app:compileDebugAndroidTestKotlin --rerun-tasks --no-daemon
/home/uniai/.local/venv314/bin/python -m pytest tools/test_p3_conformance.py tools/test_p5_cross_platform_conformance.py tools/test_p6_pilot_evaluation.py -v --tb=short
cd sdk/web && npm test && npx tsc --noEmit -p tsconfig.json
cd ../.. && git diff --check
```

Also report test counts from Gradle XML, confirm `UniAerRuntimeRenderJvmTest` executed with zero skips, and confirm generated-file drift checks pass. Do not report a command as passing unless its exit code is zero.

### D. Evidence and DAG reconciliation

1. Update `docs/p5/independent-review.md` with the fixture-by-fixture matrix, exact commands, counts and known boundaries.
2. Update `docs/p5/p5-exit-report.md` with the final P5 decision and evidence IDs/paths.
3. Update `PLANNING/unidesign_master_dag.json` P5.1/P5.3/P5.5/P5.6 statuses and `phase_status_summary`; keep P5 CONDITIONAL GO or open if any mandatory parity row is missing.
4. Correct stale P4 references/counts in `PLANNING/antigravity_plan/P5_EXECUTION_PLAN.md` and any file that still says P5 CLOSED unconditionally.
5. Do not mark P5.6 or P5 CLOSED until the independent review agrees with the actual test matrix. If an acceptance criterion cannot be met, leave it open, name the owner, and state the exact next action.

## P5 closure gate

P5 may be marked CLOSED only when:

- all listed raw proposal fixtures are covered by the declared platform validation/runtime boundaries;
- no adversarial fixture is accepted or applied on any boundary that claims validation;
- valid proposal semantics are compatible across adapters;
- L0 fallback preserves continuity/drafts on rejected or unsupported paths;
- strict TypeScript, Web tests, Python conformance, Kotlin/Robolectric tests and Android-test compilation pass with zero skipped tests;
- independent review, exit report and DAG say the same thing.

## Antigravity final response format

Return a concise report with: changed files, fixture matrix, test commands/results, remaining limitations, and whether the P5 closure gate passed. Do not claim P5 CLOSED if any gate above remains open. Do not run additional product work after this P5 handoff.

---

## Copy/paste execution prompt

```text
Implement the P5.5 handoff in PLANNING/antigravity_plan/P5_5_EXECUTION_HANDOFF.md. First inspect and preserve the current dirty working tree. Work only in /media/uniai/UniAi/PROJECTS_MIGRATED/UniDesign. Do not touch UniRetail or any consuming project. Read the listed current files, identify the real raw-validation boundary on Python/Kotlin/Web, then implement the smallest safe changes needed to execute every proposal fixture through each claimed boundary and compare semantic outcomes. Unknown fields must not be silently dropped. Do not force expected outcomes into adapters and call that parity. Run every verification command in the handoff, record exact counts, update the P5 independent review, exit report, P5 DAG statuses and stale P4 references. Preserve a conditional/open status if any gate cannot be evidenced. Finish with the required concise report and exact changed-file list.
```
