# Eight-Phase Dependency DAG (`WS-07.2`)

## 1. Phase Dependency Graph (Strictly Acyclic)

```mermaid
flowchart TD
    P0["P0 Repo Intelligence"] --> P1["P1 Core & UDC"]
    P1 --> P2["P2 14-Layer Engine"]
    P1 --> P3["P3 Design Intel"]
    P2 --> P4["P4 Compose Compiler"]
    P3 --> P4
    P2 --> P5["P5 Visual QA"]
    P4 --> P5
    P4 --> P6["P6 Pillar Adapters"]
    P5 --> P6
    P6 --> P7["P7 Hardening & Cert"]
```

---

## 2. Dependency Classification & Critical Path

- **Critical Path:** `P0 -> P1 -> P2 -> P4 -> P5 -> P6 -> P7`
- **Parallelizable Window:** Once `P1` (`core/models.py`, `contracts.py`, `registry.py`, `UniUiDesigner` shell, `uniforge ui` CLI) passes its exit gate, `P2` (14-Layer Engine) and `P3` (Design Intelligence) have **zero circular dependencies** and can be developed in parallel (though executed as distinct sequential master prompts under the 8-prompt governance rule).

| Phase | Mandatory Prerequisites | Optional / Soft Inputs | External Pillar Dependencies | Integration Gate |
| :--- | :--- | :--- | :--- | :--- |
| **P0** | None (Current Phase) | `UI_ANATOMY_BIBLE.md` | Read-only audit of all 9 pillars | Architecture Freeze + `PASS` |
| **P1** | `P0` PASS | Existing `DesignEngine` tests | `uniforge.cli` | Legacy `test_design_engine.py` + UDC schema tests pass |
| **P2** | `P1` PASS | `android_engine.py` compliance rules | `uniforge.android_engine` | All 14 layers (`L01..L14`) auditable with evidence |
| **P3** | `P1` PASS | `P2` layer tags | `UniMemory`, `UniExec` (for fetch) | Reproducible DTCG + provenance-tracked patterns |
| **P4** | `P2` PASS, `P3` PASS | `Screen Studio` (`unigov`) | `uniforge.android_engine` | Generated Kotlin/Compose compiles & passes lint/unit checks |
| **P5** | `P2` PASS, `P4` PASS | ADB / Roborazzi / Playwright | `Screen Studio`, `AndroidEngine` | Reproducible visual diffs & UI/accessibility checks |
| **P6** | `P4` PASS, `P5` PASS | `composition.py` pattern | All 9 pillars + `UniReview` | `check_dependency_dag()` = 0 cycles; E2E cross-pillar tests |
| **P7** | `P6` PASS | `UniRetail`, `UniMed`, `UniForge` specs | `UniVerify`, `UniReview`, `UniGov` | Adversarial suite + 3 target app validations + final verdict |
