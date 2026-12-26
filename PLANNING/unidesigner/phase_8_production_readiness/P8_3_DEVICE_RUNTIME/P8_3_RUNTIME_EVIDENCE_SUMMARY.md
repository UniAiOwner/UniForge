# P8.3 Per-Pilot Runtime, Accessibility, IME & Logcat Evidence

## 1. Per-Pilot Runtime Observations
- **UniRetail (`com.uniforge.uniretail`):**
  - UI Hierarchy (`logs/uniretail/ui_hierarchy.xml`): Rendered `'UniRetail'`, `'New Sale'`, `'High-frequency POS cart and payment checkout'`, `Status: Ready`, `EditText` (`[48,715][1032,907]`), `Continue` button (`[48,955][364,1099]`, `48dp` height).
  - IME Test: Tap `EditText` -> `mInputShown=true` -> typed `"POS123"` -> `KEYCODE_BACK` dismissed cleanly.
  - Screenshots: `screenshots/uniretail/uniretail_portrait.png` (`e2d0ae22...`), `uniretail_ime.png` (`fa55c6a9...`), `uniretail_after_continue.png` (`7b8a820c...`).
  - Logcat (`logs/uniretail/logcat.txt`): `NO_FATAL_OR_ANR`.
- **UniMed (`com.uniforge.unimed`):**
  - UI Hierarchy (`logs/unimed/ui_hierarchy.xml`): Rendered `'UniMed'`, `'Dispense Cart'`, `'FEFO batch dispensing and billing'`, `Status: Ready`, `EditText`, `Continue` button.
  - Interaction: Tapping `Continue` opened `AlertDialog` (`"Confirm Action"`, `"Please confirm this sensitive operation."`, `"Cancel"`, `"Confirm"`), verifying the P8.2 `onEvent(event)` fix at runtime.
  - Security Observation: `FLAG_SECURE` blocked window pixels in `screencap` (`unimed_portrait.png` = `21 KB`), confirming runtime `FLAG_SECURE` enforcement.
  - Logcat (`logs/unimed/logcat.txt`): `NO_FATAL_OR_ANR`. CameraX remains deferred to P8.4.
- **UniForge (`com.uniforge.uniforge`):**
  - UI Hierarchy (`logs/uniforge/ui_hierarchy.xml`): Rendered `'UniForge'`, `'Suite Status'`, `'Terminal status and diagnostic summary'`, `Status: Ready`, `EditText`, `Continue` button.
  - Adaptive & Font Scale: Tested `font_scale=2.0` (`uniforge_font_2x.png`, `5864d39c...`) and landscape rotation (`uniforge_landscape.png`, `8b482ab7...`), then restored `font_scale=1.0`, `accel_rot=1`, `user_rot=0`.
  - Logcat (`logs/uniforge/logcat.txt`): `NO_FATAL_OR_ANR`.

## 2. Screen-State & Verification Classification
- `Content` (`Status: Ready`): **PASS** (verified on all 3 apps).
- `Loading`, `Empty`, `Error`, `Offline`: **UNVERIFIED_RUNTIME_STATE** (present in generated `*State.kt`, not triggered by starter UI).
- Touch Targets (`48dp` height `144px` @ `480dpi`), Labels & `contentDescription`: **PASS** (`uiautomator`).
- Live TalkBack Spoken Traversal & Macrobenchmark: **UNVERIFIED** (`a11y_services=null`, benchmark not run).
