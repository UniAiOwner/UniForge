# Screen Studio — SS-HO-06 Final Handover Evidence

**Date:** `2026-12-26`  
**UniForge Repo:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`  
**Target Android Repo (Isolated Test Adapter):** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniDesign`

## 1. Real Host-Side Compose Snapshot Qualification (`SS-HO-02..05`)
- **Preserved Target Toolchain:** AGP `8.13.2`, Kotlin `2.2.20`, Gradle `8.14.5`, Compose BOM `2025.10.01`, `compileSdk 36`, Robolectric `4.14.1`, JDK `17` (`/usr/lib/jvm/java-17-openjdk-amd64`).
- **Isolated Adapter Files (`UniDesign`):** `build.gradle.kts`, `app/build.gradle.kts` (`roborazzi:1.43.1` + `kotlinx-serialization-json:1.8.1`), and `app/src/test/java/com/unidesign/showcase/DashboardScreenSnapshotTest.kt`. Zero UI or business code modified.
- **UniForge Fix (`packages/unigov/src/unigov/screen_blueprint.py`):** Fixed `extract_screen_blueprint` to prefer `@Composable fun <stem>` / top-level composables over enum helper `@Composable fun label()`.

## 2. Exact Verified `unigov screen-render` Results (`engine="roborazzi"`, `render_kind="native-compose"`)
- `--profile standard`: `1031x2291`, `non_blank=true`, `visual_score=76.0` (`/tmp/unidesign_standard.png`)
- `--profile compact`: `945x2100`, `non_blank=true`, `visual_score=77.2` (`/tmp/unidesign_compact.png`)
- `--profile tablet`: `1440x900`, `non_blank=true`, `visual_score=73.7`, renders `Expanded` navigation rail + 4-col KPI cards (`/tmp/unidesign_tablet.png`)
- Honest Adapter Flags: `application_status: "adapter-declared"`, `theme_status: "adapter-declared"`, `insets_status: "requested-only; adapter inset handling unverified"`.

## 3. Concurrent Cgroup Hardening (`UniExec`)
- **Fix (`packages/uniexec/src/uniexec/platforms/cgroups.py`):** Host-PID-scoped `uniexec-{os.getpid()}-{uuid.uuid4().hex}` naming + `EBUSY` retry loop on `rmdir()` in `CgroupV2Lease.close()`, with PID/lease-scoped assertions in integration tests.
- **Stress Verification:** Dual simultaneous `pytest -q packages/uniexec/tests/` -> `215 passed` + `215 passed` (`exit 0`).
