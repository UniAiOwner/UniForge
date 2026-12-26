# P8.2 Compiler-to-APK Integration Summary

All three canonical pilots (`UniRetail`, `UniMed`, `UniForge`) completed the full `UDC -> Typed IR -> Compose -> SafeSourceWriter -> Gradle Wrapper 8.14.5 -> :app:assembleDebug -> aapt/ZIP verification` pipeline in isolated workspaces under `/tmp/p8_2_pilots/`.

- **UniRetail (`com.uniforge.uniretail`):** `BUILD_PASS` (`111.39s`, `9,141,641` bytes)
- **UniMed (`com.uniforge.unimed`):** Initial `BUILD_FAIL` exposed a genuine P4 `screen_generator.py:38` confirm-dialog bug (`stateHolder.onEvent(event)` -> fixed to `onEvent(event)`), then rebuilt to **`BUILD_PASS`** (`19.18s`, `9,141,625` bytes)
- **UniForge (`com.uniforge.uniforge`):** `BUILD_PASS` (`37.84s`, `9,125,225` bytes)
