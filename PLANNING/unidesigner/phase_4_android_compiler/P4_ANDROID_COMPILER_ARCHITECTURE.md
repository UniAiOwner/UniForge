# P4 Android Compiler Architecture (`WS-02`)

**Module:** `src/uniforge/ui_designer/android/compiler.py` (`AndroidComposeCompiler`)  
**Pipeline:** UDC Validation -> Target Validation -> `AndroidProjectIR` -> Theme/Component/Navigation/MVI/Adaptive/Screen/Shell Emission -> `SafeSourceWriter` -> `AndroidEngine.check_compliance()` -> `LayerAuditEngine.audit()` -> Gradle Check (if `gradlew` present).
