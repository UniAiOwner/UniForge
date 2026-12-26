# `src/uniforge/mesh` — UniForge Mesh Protocol (`UMP-01`)

Provides 2-way and multi-way reactive coordination across UniForge pillars (`councils`, `ui_designer`, `unibus`, `uniexec`, `unigov`, `unimemory`, `unireview`, `uniskill`, `unitie`, `univerify`, `uniwatch`) over `UniBus` without introducing circular imports into the 11-package dependency DAG.

## Modules

| File | Responsibility | Key Symbols |
| :--- | :--- | :--- |
| `__init__.py` | `UMP-01` protocol package marker | — |
| `dispatcher.py` | Reactive dispatch loop, SHA-256 revision tracking, idempotency keys, and 2-way negotiation | `make_idempotency_key`, `file_sha256`, `RevisionEntry`, `MeshRevisionTracker`, `MeshContext`, `MeshPillarPort`, `MeshDispatcher` |
| `adapters.py` | Concrete pillar adapters binding `UniWatch`, `UniReview`, `UiDesigner`, `UniVerify`, and `UniGov` onto `MeshDispatcher` | `UniWatchMeshAdapter`, `UniReviewMeshAdapter`, `UiDesignerMeshAdapter`, `UniVerifyMeshAdapter`, `UniGovMeshAdapter`, `build_default_mesh` |

## Design Invariants

- **Idempotent Loop Prevention:** Every dispatched event carries an idempotency key and content `file_sha256` tracked via `MeshRevisionTracker` so reactive cross-pillar updates cannot trigger infinite feedback storms.
- **DAG Preservation:** Adapters live in `src/uniforge/mesh` rather than inside `packages/*`, keeping all 11 pillar packages strictly acyclic.

## Parent & Tests

- Parent orchestrator: [`../README.md`](../README.md)
- Verified by: `tests/test_mesh_dispatcher.py`
