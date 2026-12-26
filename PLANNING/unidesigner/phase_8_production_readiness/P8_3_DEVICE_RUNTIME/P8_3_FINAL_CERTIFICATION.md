# P8.3 Final Certification

- **Gate Decision:** **`P8_3_CONDITIONAL_PASS`**
- **Target Device:** `RMX3998` (`XGQ8JFZXEITGJ7IB`, Android `16`, API `36`) — state restored (`font_scale=1.0`, `accel_rot=1`, `user_rot=0`).
- **Verified on Physical Device:**
  - All 3 P8.2 APKs (`UniRetail`, `UniMed`, `UniForge`) matched exact P8.2 SHA-256 hashes, installed non-destructively, launched without `FATAL EXCEPTION` or `ANR`, rendered their domain entry screens, exposed `48dp` touch bounds (`[48,955][364,1099]`), handled IME input (`mInputShown=true`), rendered `UniMed` `Confirm Action` `AlertDialog` + `FLAG_SECURE`, and survived `2.0x` font scaling & landscape rotation.
- **Honest Conditional Limitations:**
  1. TalkBack live spoken traversal (`a11y_services=null`) and Macrobenchmark remain `UNVERIFIED`.
  2. Non-default MVI states (`Loading`, `Empty`, `Error`, `Offline`) remain `UNVERIFIED_RUNTIME_STATE` in starter UI.
  3. UniMed CameraX + permission rationale UX remain deferred to **P8.4**.
- **P8.4 Readiness:** **READY FOR P8.4** (authorized separately).
