# P5 Environment Discovery Specification

**Modules:** `android/runtime/environment.py` (`RuntimeEnvironmentInspector`, `parse_adb_devices_output`) & `android/runtime/device.py` (`select_target_device`)  
Parses `adb devices -l` into `device` / `offline` / `unauthorized` states, enriches only authorized devices with `getprop` & `wm size`/`wm density`, and rejects ambiguous multi-device selection unless `--device` is passed.
