# P9 14-Layer UI Audit (`UniMed` 9-Screen App)

Executed `UniUiDesigner().audit(bundle.contracts[0], Path('/tmp/p9_unimed_app'))`:

| Layer | Status | Findings |
| :--- | :-: | :-: |
| L01 — OS Shell & Brand Entry | `WARN` | 1 |
| L02 — Design Token Architecture | `PASS` | 0 |
| L03 — Typography & Optical Hierarchy | `PASS` | 0 |
| L04 — Spatial Geometry & Layout Physics | `PASS` | 0 |
| L05 — Adaptive Form Factors & Insets | `WARN` | 2 |
| L06 — Navigation & Information Topology | `PASS` | 0 |
| L07 — Component Library Anatomy | `PASS` | 0 |
| L08 — Screen State & Lifecycle | `PASS` | 0 |
| L09 — Touch Ergonomics & Haptics | `PASS` | 0 |
| L10 — Motion & GPU Surfaces | `PASS` | 0 |
| L11 — Media & Hardware UI | `PASS` | 0 |
| L12 — Security & Privacy UX | `PASS` | 0 |
| L13 — Accessibility & Internationalization | `PASS` | 0 |
| L14 — Performance & Visual QA | `PASS` | 0 |

**Static Overall:** `WARN` (`L01`, `L05`) | **Runtime Overall:** `UNVERIFIED` (TalkBack spoken traversal & Macrobenchmark deferred).
