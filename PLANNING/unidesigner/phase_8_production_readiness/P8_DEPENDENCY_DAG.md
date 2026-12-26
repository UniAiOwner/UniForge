# P8 Dependency DAG

```mermaid
flowchart TD
    P80["P8.0 Architecture Freeze"]
    P81["P8.1 Build Infra"]
    P82["P8.2 Compiler-to-APK"]
    P83["P8.3 RMX3998 Runtime"]
    P84["P8.4 UniMed CameraX"]
    P85["P8.5 Ecosystem Closure"]
    P86["P8.6 Final Cert"]

    P80 --> P81
    P81 --> P82
    P82 --> P83
    P82 --> P84
    P81 --> P85
    P83 --> P86
    P84 --> P86
    P85 --> P86
```

- `P8.0` is complete (`P8_0_ARCHITECTURE_FREEZE_PASS`).
- `P8.1` (Gradle Wrapper + `settings.gradle.kts` repository resolution + clean `:app:assembleDebug` using cached Gradle `8.14.5` & SDK `/home/uniai/Android/Sdk`) is the immediate critical path.
- `P8.3` (RMX3998 live verification) and `P8.4` (UniMed CameraX + permission rationale) run after `P8.2` (`Compiler-to-APK`).
- `P8.5` (UniGov/UniExec external coordination) is decoupled so it does not block standalone Android certification.
