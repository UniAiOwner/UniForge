"""UniForge Android Engine: Toolchain detection, Gradle error parser, Android 15/16 compliance gate, and ADB QA."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, Dict, List, Optional
from pydantic import BaseModel, Field


class ToolchainInfo(BaseModel):
    java_home: Optional[str] = None
    java_version: Optional[str] = None
    android_home: Optional[str] = None
    adb_path: Optional[str] = None
    gradlew_path: Optional[str] = None
    ready: bool = False


class GradleErrorItem(BaseModel):
    category: str
    file_path: Optional[str] = None
    line: Optional[int] = None
    message: str
    fix_hint: str = ""


class ComplianceViolation(BaseModel):
    rule_id: str
    severity: str = "ERROR"
    file_path: str
    message: str


class AndroidComplianceReport(BaseModel):
    repo_root: str
    passed: bool
    compile_sdk: Optional[int] = None
    target_sdk: Optional[int] = None
    violations: List[ComplianceViolation] = Field(default_factory=list)


class AndroidBuildReport(BaseModel):
    repo_root: str
    task: str
    passed: bool
    exit_code: int
    duration_sec: float
    apk_path: Optional[str] = None
    errors: List[GradleErrorItem] = Field(default_factory=list)
    raw_tail: str = ""


class AdbQaReport(BaseModel):
    device_serial: Optional[str] = None
    apk_path: str
    installed: bool = False
    launched: bool = False
    crash_lines: List[str] = Field(default_factory=list)
    screenshot_path: Optional[str] = None
    touch_target_violations: List[str] = Field(default_factory=list)
    passed: bool = False
    message: str = ""


class UiAuditReport(BaseModel):
    device_serial: Optional[str] = None
    screenshot_path: Optional[str] = None
    dump_xml_path: Optional[str] = None
    density_dpi: int = 420
    clickable_count: int = 0
    touch_target_violations: List[str] = Field(default_factory=list)
    overlap_violations: List[str] = Field(default_factory=list)
    passed: bool = False
    message: str = ""


class BuildHealReport(BaseModel):
    repo_root: str
    task: str
    attempts: int
    healed: bool
    rolled_back: bool = False
    initial_error_count: int
    final_error_count: int
    message: str = ""


class ReleaseCheckReport(BaseModel):
    repo_root: str
    minify_enabled: bool = False
    google_services_gitignored: bool = True
    artifact_path: Optional[str] = None
    artifact_size_mb: Optional[float] = None
    violations: List[str] = Field(default_factory=list)
    passed: bool = False


class AndroidEngine:
    """Headless Android build, compliance, and ADB QA engine for UniForge."""

    @staticmethod
    def _find_java_home() -> Optional[Path]:
        env_jh = os.environ.get("JAVA_HOME")
        if env_jh and (Path(env_jh) / "bin" / ("java.exe" if os.name == "nt" else "java")).exists():
            # Prefer JDK 21 if available on Windows even when JAVA_HOME points to 17
            pass

        candidates: List[Path] = []
        if os.name == "nt":
            for base in [
                Path(r"C:\Program Files\Eclipse Adoptium"),
                Path(r"C:\Program Files\Microsoft"),
                Path(r"C:\Program Files\Java"),
                Path(r"C:\Program Files\Android\Android Studio\jbr"),
            ]:
                if base.name == "jbr" and (base / "bin" / "java.exe").exists():
                    candidates.append(base)
                elif base.exists():
                    for child in sorted(base.iterdir(), reverse=True):
                        if child.is_dir() and (child / "bin" / "java.exe").exists():
                            candidates.append(child)
        else:
            for base in [Path("/usr/lib/jvm")]:
                if base.exists():
                    for child in sorted(base.iterdir(), reverse=True):
                        if child.is_dir() and (child / "bin" / "java").exists():
                            candidates.append(child)

        if env_jh:
            candidates.append(Path(env_jh))

        # Prefer JDK 21 first, then 17, then any valid JDK
        for ver_prefix in ("21", "17"):
            for cand in candidates:
                if ver_prefix in cand.name:
                    return cand
        return candidates[0] if candidates else None

    @staticmethod
    def _find_android_home() -> Optional[Path]:
        for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
            val = os.environ.get(var)
            if val and Path(val).exists():
                return Path(val)
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            p = Path(local_app) / "Android" / "Sdk"
            if p.exists():
                return p
        home_sdk = Path.home() / "Android" / "Sdk"
        if home_sdk.exists():
            return home_sdk
        return None

    def detect_toolchain(self, repo_root: Optional[Path] = None) -> ToolchainInfo:
        java_home = self._find_java_home()
        java_ver = None
        if java_home:
            java_bin = java_home / "bin" / ("java.exe" if os.name == "nt" else "java")
            try:
                proc = subprocess.run([str(java_bin), "-version"], capture_output=True, text=True, timeout=5)
                first_line = (proc.stderr or proc.stdout).splitlines()[0] if (proc.stderr or proc.stdout) else ""
                java_ver = first_line.strip()
            except Exception:
                java_ver = java_home.name

        android_home = self._find_android_home()
        adb_path = None
        if android_home:
            adb_cand = android_home / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
            if adb_cand.exists():
                adb_path = str(adb_cand)
        if not adb_path:
            adb_path = shutil.which("adb")

        gradlew_path = None
        if repo_root:
            gw = repo_root.resolve() / ("gradlew.bat" if os.name == "nt" else "gradlew")
            if gw.exists():
                gradlew_path = str(gw)

        ready = bool(java_home and android_home)
        return ToolchainInfo(
            java_home=str(java_home) if java_home else None,
            java_version=java_ver,
            android_home=str(android_home) if android_home else None,
            adb_path=adb_path,
            gradlew_path=gradlew_path,
            ready=ready,
        )

    @staticmethod
    def parse_gradle_errors(output: str) -> List[GradleErrorItem]:
        """Parses Gradle/Kotlin/AAPT/Test output into structured repairable error items."""
        errors: List[GradleErrorItem] = []
        seen: set[str] = set()

        def _add(item: GradleErrorItem) -> None:
            key = f"{item.category}:{item.file_path}:{item.line}:{item.message[:80]}"
            if key not in seen:
                seen.add(key)
                errors.append(item)

        # 1. Kotlin compiler errors: e: file:///path/File.kt:12:5 message
        for m in re.finditer(r"e:\s+(?:file:///)?([^\r\n:]+(?::[^\r\n:]+)?):(\d+):\d+\s+(.+)", output):
            _add(
                GradleErrorItem(
                    category="KOTLIN_COMPILE",
                    file_path=m.group(1),
                    line=int(m.group(2)),
                    message=m.group(3).strip(),
                    fix_hint="Inspect Kotlin symbol/import/type mismatch at reported line.",
                )
            )

        # 2. AAPT resource errors
        for m in re.finditer(r"ERROR:\s+([^\r\n]+?):(\d+)(?:-\d+)?:\s+AAPT:\s+error:\s+(.+)", output):
            _add(
                GradleErrorItem(
                    category="AAPT_RESOURCE",
                    file_path=m.group(1).strip(),
                    line=int(m.group(2)),
                    message=m.group(3).strip(),
                    fix_hint="Add missing XML resource (themes.xml, strings.xml, or drawable) or fix manifest reference.",
                )
            )

        # 3. Missing google-services.json
        if "File google-services.json is missing" in output or "No matching client found for package name" in output:
            _add(
                GradleErrorItem(
                    category="FIREBASE_CONFIG",
                    file_path="app/google-services.json",
                    message="Missing or mismatched package_name in app/google-services.json",
                    fix_hint="Place valid gitignored app/google-services.json matching applicationId.",
                )
            )

        # 4. Missing SDK / Java toolchain
        if "SDK location not found" in output:
            _add(
                GradleErrorItem(
                    category="MISSING_ANDROID_SDK",
                    message="Android SDK not found (ANDROID_HOME unset)",
                    fix_hint="Install Android SDK cmdline-tools and set ANDROID_HOME.",
                )
            )
        if "Cannot find a Java installation" in output or "JAVA_HOME is not set" in output:
            _add(
                GradleErrorItem(
                    category="MISSING_JDK",
                    message="Matching JDK toolchain not found",
                    fix_hint="Install JDK 21 and set JAVA_HOME.",
                )
            )

        # 5. Unit test failures
        for m in re.finditer(r"^([A-Za-z0-9_$.]+)\s+>\s+([A-Za-z0-9_$.]+)\s+FAILED", output, re.MULTILINE):
            _add(
                GradleErrorItem(
                    category="UNIT_TEST_FAILED",
                    file_path=m.group(1),
                    message=f"{m.group(1)}.{m.group(2)} failed",
                    fix_hint="Inspect unit test assertion or dispatcher/state logic.",
                )
            )

        return errors

    def check_compliance(self, repo_root: Path) -> AndroidComplianceReport:
        """Static Android 15/16 & Law-000/ACC-001 compliance audit."""
        abs_root = repo_root.resolve()
        violations: List[ComplianceViolation] = []
        compile_sdk: Optional[int] = None
        target_sdk: Optional[int] = None

        gradle_kts = abs_root / "app" / "build.gradle.kts"
        if gradle_kts.exists():
            txt = gradle_kts.read_text(encoding="utf-8", errors="ignore")
            cm = re.search(r"compileSdk\s*=?\s*(\d+)", txt)
            tm = re.search(r"targetSdk\s*=?\s*(\d+)", txt)
            if cm:
                compile_sdk = int(cm.group(1))
                if compile_sdk < 35:
                    violations.append(
                        ComplianceViolation(
                            rule_id="AND-001",
                            file_path="app/build.gradle.kts",
                            message=f"compileSdk={compile_sdk} < 35 (Android 15/16 target required)",
                        )
                    )
            if tm:
                target_sdk = int(tm.group(1))
                if target_sdk < 35:
                    violations.append(
                        ComplianceViolation(
                            rule_id="AND-001",
                            file_path="app/build.gradle.kts",
                            message=f"targetSdk={target_sdk} < 35 (Android 15/16 target required)",
                        )
                    )

        manifest = abs_root / "app" / "src" / "main" / "AndroidManifest.xml"
        if manifest.exists():
            mtxt = manifest.read_text(encoding="utf-8", errors="ignore")
            if 'android:allowBackup="false"' not in mtxt:
                violations.append(
                    ComplianceViolation(
                        rule_id="AND-005",
                        severity="WARNING",
                        file_path="app/src/main/AndroidManifest.xml",
                        message="Set android:allowBackup=\"false\" for financial/offline-first data security.",
                    )
                )

        src_main = abs_root / "app" / "src" / "main"
        if src_main.exists():
            for kt in src_main.rglob("*.kt"):
                rel = str(kt.relative_to(abs_root)).replace("\\", "/")
                content = kt.read_text(encoding="utf-8", errors="ignore")
                from univerify.invariants import strip_code_comments

                code_only = strip_code_comments(content, ext="kt")
                if "fallbackToDestructiveMigration" in code_only:
                    violations.append(
                        ComplianceViolation(
                            rule_id="AND-002",
                            file_path=rel,
                            message="Forbidden fallbackToDestructiveMigration() detected; use explicit Room Migration.",
                        )
                    )
                if "@Suppress(" in code_only or "@SuppressLint(" in code_only:
                    violations.append(
                        ComplianceViolation(
                            rule_id="LAW-000",
                            file_path=rel,
                            message="Forbidden @Suppress / @SuppressLint shortcut detected.",
                        )
                    )
                if "/domain/" in f"/{rel}" or "/data/local/entity/" in f"/{rel}":
                    if re.search(r"\b(?:Double|Float)\b", code_only):
                        violations.append(
                            ComplianceViolation(
                                rule_id="ACC-001",
                                file_path=rel,
                                message="Floating-point type (Double/Float) forbidden in domain/entity money models; use Long paise.",
                            )
                        )

        hard_errors = [v for v in violations if v.severity == "ERROR"]
        return AndroidComplianceReport(
            repo_root=str(abs_root),
            passed=len(hard_errors) == 0,
            compile_sdk=compile_sdk,
            target_sdk=target_sdk,
            violations=violations,
        )

    def run_gradle(self, repo_root: Path, task: str = ":app:testDebugUnitTest", timeout: int = 600) -> AndroidBuildReport:
        abs_root = repo_root.resolve()
        tc = self.detect_toolchain(abs_root)
        if not tc.gradlew_path:
            return AndroidBuildReport(
                repo_root=str(abs_root),
                task=task,
                passed=False,
                exit_code=1,
                duration_sec=0.0,
                errors=[GradleErrorItem(category="NO_GRADLEW", message="gradlew/gradlew.bat not found")],
            )

        env = os.environ.copy()
        if tc.java_home:
            env["JAVA_HOME"] = tc.java_home
            env["PATH"] = f"{Path(tc.java_home) / 'bin'}{os.pathsep}{env.get('PATH', '')}"
        if tc.android_home:
            env["ANDROID_HOME"] = tc.android_home
            env["PATH"] = f"{Path(tc.android_home) / 'platform-tools'}{os.pathsep}{env.get('PATH', '')}"

        t0 = time.monotonic()
        proc = subprocess.run(
            [tc.gradlew_path, task, "--no-daemon"],
            cwd=str(abs_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        elapsed = round(time.monotonic() - t0, 2)
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        tail = "\n".join(combined.splitlines()[-25:])

        apk_path = None
        debug_apk = abs_root / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
        if debug_apk.exists():
            apk_path = str(debug_apk)

        parsed_errors = [] if proc.returncode == 0 else self.parse_gradle_errors(combined)
        return AndroidBuildReport(
            repo_root=str(abs_root),
            task=task,
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            duration_sec=elapsed,
            apk_path=apk_path,
            errors=parsed_errors,
            raw_tail=tail,
        )

    def adb_devices(self) -> List[str]:
        tc = self.detect_toolchain()
        if not tc.adb_path:
            return []
        proc = subprocess.run([tc.adb_path, "devices"], capture_output=True, text=True, timeout=10)
        devices: List[str] = []
        for line in proc.stdout.splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        return devices

    def adb_qa(
        self, apk_path: Path, package_name: str, screenshot_out: Optional[Path] = None
    ) -> AdbQaReport:
        tc = self.detect_toolchain()
        if not tc.adb_path:
            return AdbQaReport(apk_path=str(apk_path), message="adb binary not found in ANDROID_HOME/platform-tools")
        devices = self.adb_devices()
        if not devices:
            return AdbQaReport(apk_path=str(apk_path), message="No online ADB devices connected (connect USB/Wi-Fi or start emulator)")
        serial = devices[0]
        if not apk_path.exists():
            return AdbQaReport(device_serial=serial, apk_path=str(apk_path), message="APK file does not exist")

        inst = subprocess.run([tc.adb_path, "-s", serial, "install", "-r", str(apk_path)], capture_output=True, text=True, timeout=60)
        if inst.returncode != 0:
            return AdbQaReport(device_serial=serial, apk_path=str(apk_path), message=f"adb install failed: {inst.stderr or inst.stdout}")

        subprocess.run([tc.adb_path, "-s", serial, "logcat", "-c"], capture_output=True, timeout=10)
        launch = subprocess.run(
            [tc.adb_path, "-s", serial, "shell", "monkey", "-p", package_name, "-c", "android.intent.category.LAUNCHER", "1"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        time.sleep(3)
        logs = subprocess.run([tc.adb_path, "-s", serial, "logcat", "-d"], capture_output=True, text=True, timeout=15)
        crash_lines = [
            ln for ln in (logs.stdout or "").splitlines()
            if ("FATAL EXCEPTION" in ln or "ANR in" in ln) and package_name in (logs.stdout or "")
        ]
        launched = launch.returncode == 0
        touch_violations: List[str] = []
        saved_shot: Optional[str] = None
        if screenshot_out is not None and launched:
            ui_audit = self.screencap_and_uiautomator_audit(screenshot_out, serial=serial)
            saved_shot = ui_audit.screenshot_path
            touch_violations = ui_audit.touch_target_violations

        passed = launched and len(crash_lines) == 0
        return AdbQaReport(
            device_serial=serial,
            apk_path=str(apk_path),
            installed=True,
            launched=launched,
            crash_lines=crash_lines[:10],
            screenshot_path=saved_shot,
            touch_target_violations=touch_violations,
            passed=passed,
            message="ADB smoke launch passed with zero fatal crashes" if passed else "Launch or logcat fatal error detected",
        )

    @staticmethod
    def audit_uiautomator_xml(xml_text: str, density_dpi: int = 420) -> tuple[int, List[str], List[str]]:
        """Parse uiautomator XML bounds for <48dp touch targets and overlapping clickable elements."""
        scale = max(density_dpi, 160) / 160.0
        touch_violations: List[str] = []
        overlap_violations: List[str] = []
        clickable_boxes: List[tuple[str, int, int, int, int]] = []
        bounds_re = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")

        root = ET.fromstring(xml_text)
        for node in root.iter("node"):
            if node.attrib.get("clickable") != "true":
                continue
            m = bounds_re.match(node.attrib.get("bounds", ""))
            if not m:
                continue
            x1, y1, x2, y2 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
            w_dp = (x2 - x1) / scale
            h_dp = (y2 - y1) / scale
            label = node.attrib.get("resource-id") or node.attrib.get("content-desc") or node.attrib.get("text") or "clickable_node"
            if w_dp < 48.0 or h_dp < 48.0:
                touch_violations.append(f"{label} ({w_dp:.1f}x{h_dp:.1f}dp < 48dp)")
            for prev_label, px1, py1, px2, py2 in clickable_boxes:
                if x1 < px2 and x2 > px1 and y1 < py2 and y2 > py1:
                    overlap_violations.append(f"{label} overlaps {prev_label}")
            clickable_boxes.append((label, x1, y1, x2, y2))

        return len(clickable_boxes), touch_violations, overlap_violations

    def screencap_and_uiautomator_audit(
        self, out_png: Path, serial: Optional[str] = None
    ) -> UiAuditReport:
        tc = self.detect_toolchain()
        if not tc.adb_path:
            return UiAuditReport(message="adb binary not found")
        devices = self.adb_devices()
        target_serial = serial or (devices[0] if devices else None)
        if not target_serial:
            return UiAuditReport(message="No online ADB devices connected")

        out_png = Path(out_png).resolve()
        out_png.parent.mkdir(parents=True, exist_ok=True)
        shot_proc = subprocess.run(
            [tc.adb_path, "-s", target_serial, "exec-out", "screencap", "-p"],
            capture_output=True,
            timeout=20,
        )
        if shot_proc.returncode != 0 or not shot_proc.stdout:
            return UiAuditReport(device_serial=target_serial, message="adb screencap failed")
        out_png.write_bytes(shot_proc.stdout)

        dpi_proc = subprocess.run(
            [tc.adb_path, "-s", target_serial, "shell", "wm", "density"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        density_dpi = 420
        m_dpi = re.search(r"(\d+)", dpi_proc.stdout or "")
        if m_dpi:
            density_dpi = int(m_dpi.group(1))

        dump_xml_path = out_png.with_suffix(".xml")
        subprocess.run(
            [tc.adb_path, "-s", target_serial, "shell", "uiautomator", "dump", "/sdcard/window_dump.xml"],
            capture_output=True,
            timeout=20,
        )
        subprocess.run(
            [tc.adb_path, "-s", target_serial, "pull", "/sdcard/window_dump.xml", str(dump_xml_path)],
            capture_output=True,
            timeout=20,
        )

        clickable_count = 0
        touch_v: List[str] = []
        overlap_v: List[str] = []
        if dump_xml_path.exists():
            clickable_count, touch_v, overlap_v = self.audit_uiautomator_xml(
                dump_xml_path.read_text(encoding="utf-8", errors="ignore"),
                density_dpi=density_dpi,
            )

        passed = len(touch_v) == 0 and len(overlap_v) == 0
        return UiAuditReport(
            device_serial=target_serial,
            screenshot_path=str(out_png),
            dump_xml_path=str(dump_xml_path) if dump_xml_path.exists() else None,
            density_dpi=density_dpi,
            clickable_count=clickable_count,
            touch_target_violations=touch_v,
            overlap_violations=overlap_v,
            passed=passed,
            message="UI bounds audit passed" if passed else "Touch target or overlap violation detected",
        )

    def build_heal(
        self,
        repo_root: Path,
        task: str = "assembleDebug",
        max_attempts: int = 3,
        patch_fn: Optional[Callable[[List[GradleErrorItem]], bool]] = None,
        build_fn: Optional[Callable[[Path, str], AndroidBuildReport]] = None,
    ) -> BuildHealReport:
        """Bounded build-heal retry loop with Git rollback if errors fail to decrease."""
        abs_root = Path(repo_root).resolve()
        runner = build_fn or self.run_gradle
        has_git = (abs_root / ".git").exists()

        initial_report = runner(abs_root, task)
        initial_err_count = len(initial_report.errors) if not initial_report.passed else 0
        if initial_report.passed:
            return BuildHealReport(
                repo_root=str(abs_root),
                task=task,
                attempts=1,
                healed=True,
                initial_error_count=0,
                final_error_count=0,
                message="Build already clean",
            )

        current = initial_report
        rolled_back = False
        attempts = 0
        for _ in range(max_attempts):
            attempts += 1
            if patch_fn is None or not patch_fn(current.errors):
                break
            next_report = runner(abs_root, task)
            if next_report.passed:
                return BuildHealReport(
                    repo_root=str(abs_root),
                    task=task,
                    attempts=attempts,
                    healed=True,
                    rolled_back=rolled_back,
                    initial_error_count=initial_err_count,
                    final_error_count=0,
                    message=f"Healed build in {attempts} attempt(s)",
                )
            if len(next_report.errors) >= len(current.errors):
                if has_git:
                    subprocess.run(
                        ["git", "checkout", "--", "."],
                        cwd=str(abs_root),
                        capture_output=True,
                        check=False,
                    )
                rolled_back = True
                return BuildHealReport(
                    repo_root=str(abs_root),
                    task=task,
                    attempts=attempts,
                    healed=False,
                    rolled_back=True,
                    initial_error_count=initial_err_count,
                    final_error_count=len(next_report.errors),
                    message="Patch did not reduce Gradle errors; rolled back safely",
                )
            current = next_report

        return BuildHealReport(
            repo_root=str(abs_root),
            task=task,
            attempts=attempts,
            healed=False,
            rolled_back=rolled_back,
            initial_error_count=initial_err_count,
            final_error_count=len(current.errors),
            message="Build-heal exhausted attempts without clean build",
        )

    def release_check(self, repo_root: Path, run_bundle: bool = False, max_size_mb: float = 50.0) -> ReleaseCheckReport:
        """Verify R8 minifyEnabled, google-services.json gitignore hygiene, and optional release bundle."""
        abs_root = Path(repo_root).resolve()
        violations: List[str] = []

        app_gradle = abs_root / "app" / "build.gradle.kts"
        if not app_gradle.exists():
            app_gradle = abs_root / "app" / "build.gradle"
        minify_enabled = False
        if app_gradle.exists():
            txt = app_gradle.read_text(encoding="utf-8", errors="ignore")
            minify_enabled = bool(re.search(r"(?:isMinifyEnabled|minifyEnabled)\s*=?\s*true", txt))
        if not minify_enabled:
            violations.append("Release R8 shrinking (isMinifyEnabled = true) is not enabled in app/build.gradle(.kts).")

        gs_file = abs_root / "app" / "google-services.json"
        gs_gitignored = True
        if gs_file.exists():
            gi = abs_root / ".gitignore"
            gi_txt = gi.read_text(encoding="utf-8", errors="ignore") if gi.exists() else ""
            if "google-services.json" not in gi_txt:
                gs_gitignored = False
                violations.append("app/google-services.json exists but is missing from .gitignore.")

        artifact_path: Optional[str] = None
        artifact_size_mb: Optional[float] = None
        if run_bundle:
            rep = self.run_gradle(abs_root, ":app:bundleRelease")
            if not rep.passed:
                violations.append(f":app:bundleRelease failed with exit code {rep.exit_code}")
            aab = abs_root / "app" / "build" / "outputs" / "bundle" / "release" / "app-release.aab"
            if aab.exists():
                artifact_path = str(aab)
                artifact_size_mb = round(aab.stat().st_size / (1024 * 1024), 2)
                if artifact_size_mb > max_size_mb:
                    violations.append(f"Release AAB size {artifact_size_mb}MB exceeds {max_size_mb}MB budget.")

        return ReleaseCheckReport(
            repo_root=str(abs_root),
            minify_enabled=minify_enabled,
            google_services_gitignored=gs_gitignored,
            artifact_path=artifact_path,
            artifact_size_mb=artifact_size_mb,
            violations=violations,
            passed=len(violations) == 0,
        )
