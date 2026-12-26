# P8.4 REC — Permission Settings Roundtrip

**Device:** realme RMX3998 (`XGQ8JFZXEITGJ7IB`)
**Status:** `PARTIAL / SETTINGS UI VERIFIED`

## Observed Evidence
- `android.settings.APPLICATION_DETAILS_SETTINGS -d package:com.uniforge.unimed` opened UniMed App Info (`evidence/settings_app_info.png`).
- Navigating to **Permissions** -> **Camera** opened the Android 16 system permission toggle (`Allow only while using the app`, `Ask every time`, `Don't allow`) (`evidence/settings_camera_perm.png`).
- **Automated Gap (`UNVERIFIED` on device):** During automated ADB tapping of the 2nd OS permission dialog, `CAMERA` became granted rather than reaching `DENIED_PERMANENTLY` UI on-device (`p84_perm_denied.xml`). The `DENIED_PERMANENTLY` FSM transition and `"Open App Settings"` (`ACTION_APPLICATION_DETAILS_SETTINGS`) deep-link remain verified in compiled Kotlin (`25e_perm_denied` + `CameraScannerPane.kt`) and unit tests, while interactive 2-denial -> `"Open App Settings"` -> grant roundtrip on RMX3998 requires manual tap confirmation.
