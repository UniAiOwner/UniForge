# P8.3 Device Preflight, Artifact Integrity & Installation Report

- **Target Device:** `RMX3998` (`realme`, Android `16`, API `36`, serial `XGQ8JFZXEITGJ7IB`, `1080x2400`, `480 dpi`)
- **Initial Device Baseline:** `font_scale=1.0`, `accel_rot=1`, `user_rot=0`, `a11y_services=null`, Battery `55%`, Storage `37G` free.
- **Restored Post-Test State:** `font_scale=1.0`, `accel_rot=1`, `user_rot=0` (verified via `adb shell settings get`).

| Pilot | Package | APK Size | SHA-256 (Exact P8.2 Match) | Install (`install -r`) | Launch (`monkey`) | Live PID |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: |
| **UniRetail** | `com.uniforge.uniretail` | `9,141,641` | `46ba440aeb49fa221bfff0f40d40828a5b60e6066b9054da17ceef716695d959` | **Success** | **Success** | `14407` |
| **UniMed** | `com.uniforge.unimed` | `9,141,625` | `38eee9b020021cb782e0d35a52faf846b5e02df928a209f566ea2124fe8852a2` | **Success** | **Success** | `15846` |
| **UniForge** | `com.uniforge.uniforge` | `9,125,225` | `dbe2e463c4587a62e2527d24dca2dcd489a9df0d77c92db9ad149db8e2209324` | **Success** | **Success** | `16528` |
