# ODE-020 Phase 2A — Signing Identity Recovery Report

**Status:** `READY_FOR_NON_DESTRUCTIVE_INSTALL`  
**Target Device:** `XGQ8JFZXEITGJ7IB`  
**Target Package:** `com.unicore.uniretail`

## 1. Root Cause of Earlier `INSTALL_FAILED_UPDATE_INCOMPATIBLE`
- On Linux, JVM `System.getProperty("user.home")` reads `/etc/passwd` (`/home/uniai`), which was not mounted inside `bwrap`, and `ANDROID_USER_HOME` was not set. As a result, AGP generated an ephemeral `debug.keystore` instead of using `/home/uniai/.android/debug.keystore`.
- Fix applied in `packages/uniexec/src/uniexec/platforms/jvm_gradle.py`: added `--setenv ANDROID_USER_HOME <isolated_home>/.android` and `--setenv JAVA_TOOL_OPTIONS -Duser.home=<isolated_home>` alongside read-only `--ro-bind` of `/home/uniai/.android/debug.keystore`.

## 2. Certificate Fingerprint Verification
- **Installed `com.unicore.uniretail` (`/data/app/.../base.apk`):**
  - `CN=Android Debug`
  - `SHA-256: 6ece426f31ec1d3c3451907555a8dada038d48288be49e455160cd34fb5388a3`
- **Host `/home/uniai/.android/debug.keystore`:**
  - `SHA-256: 6E:CE:42:6F:31:EC:1D:3C:34:51:90:75:55:A8:DA:DA:03:8D:48:28:8B:E4:9E:45:51:60:CD:34:FB:53:88:A3`
- **Rebuilt APK (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail/app/build/outputs/apk/debug/app-debug.apk`, `ODE-020-PHASE2A-BUILD`):**
  - `SHA-256 Cert: 6ece426f31ec1d3c3451907555a8dada038d48288be49e455160cd34fb5388a3` (**EXACT MATCH**)
  - `APK File SHA-256: 66a7fd7548bfc7d57c7e9083915ad4acb3bbebca29d594e8a52290d746adf849`
