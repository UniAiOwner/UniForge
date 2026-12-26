# P7 Gate Execution Register

**Purpose:** Durable source-of-truth summary for P7 governance work, evidence gates, and the next safe UniDesign-only task.

## Closure boundary

P6 is **CLOSED** for P6.0–P6.6. The prior P6-FU-01-02/03 labels were superseded and moved into P7.6 as UX evidence tasks. This register does not claim the study occurred, authorize a product, complete a consumer pilot, or approve an external preview. P7 remains open.

## Current evidence state

| Task | State | Meaning |
|---|---|---|
| `P6-FU-01-01` | COMPLETED | Study protocol is ready; no human sessions are implied. |
| `P6-FU-01-02/03` | CANCELLED / SUPERSEDED | Removed from P6 scope; corresponding study work is tracked under P7.6. |
| `P7.6-UX-01/02` | PLANNED EVIDENCE STAGES in the master DAG | Sessions have not occurred; these are not separate UniGov task rows. The parent UniGov `P7.6-01` is BLOCKED and its audited description carries the study/sign-off gate. |
| `P7.4-AUTH-CANDIDATE` | BLOCKED | The shared file is a template only. It is not a product authorization. |
| `P7.4-01` | BLOCKED | Requires P7.2, P7.3, technical checks, and verified product-specific authorization; no human-study dependency. |
| `P7.5-01` | COMPLETED | Extension/theme governance policy is published and verified. |
| `P7.6-01` | BLOCKED | External preview remains gated by P7.4, P7.5, P7.6-UX-02, and support/security readiness. |
| `P7.7-SPEC-01` | COMPLETED | Health-governance specification is published; live adopter telemetry remains inactive. |
| Gate-model documentation | COMPLETE | Gate model and next safe work are recorded in this register and the master plan. |

## Product authorization rule

The generic `P7.4-AUTH-CANDIDATE` task is a **gate coordinator**, not blanket approval. Once a candidate is explicitly selected, create a distinct `P7.4-AUTH-<PRODUCT>` UniGov task and a separate record copied from [`product-authorization-template.md`](product-authorization-template.md). The record must name the approving owner, exact repository and allowed paths, purpose, permitted actions, expiry, and written approval. The candidate-specific task must be verified before the coordinator and corresponding pilot can close. One product's approval never authorizes another product.

No UniRetail, UniMed, or other consumer repository may be read or changed before its exact product-specific authorization is recorded. Human-study sign-off is required for P7.6 external preview, not P7.4 first-party pilot qualification.

## Human-study rule

The protocol is ready; actual sessions are not represented as complete. `P7.6-UX-01` requires at least five consented real operators using only synthetic queues. `P7.6-UX-02` requires de-identified session evidence, formative analysis, UX review, and founder sign-off. These evidence stages qualify P7.6 and do not reopen P6. UniGov currently enforces them as a hard blocker on `P7.6-01`, because plan ingestion did not materialize separate child task rows.

## Next work

The readiness specification in [`external-preview-readiness-spec.md`](external-preview-readiness-spec.md) defines a documentation-only next step. It must not access consumer repositories, claim operational readiness, activate adopter telemetry, or remove the P7.6 UX-study gate. The actual `P7.6-01` decision remains blocked until its dependencies and operational support evidence pass.
