# P8 Workstream Ownership & P5 Reuse Map

| Workstream | Owner | Reused P5/P6 Capabilities | P8 Target Files / Scope |
| :--- | :--- | :--- | :--- |
| **WS-01 (P8.1)** Build Infra | Android Build & Platform | `environment.py`, `android/runtime/build.py` | `os_shell.py` (`settings.gradle.kts` repos, wrapper generation/bootstrap, `local.properties` SDK), `environment.py` (discover cached Gradle if needed) |
| **WS-02 (P8.2)** Compiler-to-APK | UniUiDesigner Compiler | `AndroidComposeCompiler`, `SafeSourceWriter`, `AndroidEngine` | Representative UniRetail, UniMed, UniForge pilots -> `:app:assembleDebug` |
| **WS-03 (P8.3)** Device Runtime | Android Runtime & QA | `device.py`, `screenshot.py`, `visual_qa/baseline.py`, `comparison.py`, `orchestrator.py` | Live `RMX3998` (`XGQ8JFZXEITGJ7IB`, Android 16 / API 36) installation, screenshots, TalkBack, `2.0x` font, IME, Macrobenchmark |
| **WS-04 (P8.4)** UniMed CameraX | Android UI + UniMed | `privacy.py`, `layer_audit.py` (`L11`/`L12`) | CameraX GS1 DataMatrix + runtime permission rationale + denial/permanent-denial states |
| **WS-05 (P8.5)** Ecosystem Closure | Integration + Pillar Owners | `integrations/adapters/unigov.py`, `uniexec.py` | UniGov approval endpoint coordination; UniExec live `bwrap` privilege check |
| **WS-06 (P8.6)** Final Cert | Certification / Review | `tests/ui_designer/`, `uniforge doctor`, `check_dependency_dag()` | Evidence-backed final P8 certification dossier |
