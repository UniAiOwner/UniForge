"""UniForge Android Engine: Toolchain detection, Gradle error parser, Android 15/16 compliance gate, and ADB QA."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional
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
    passed: bool = False
    message: str = ""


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
                code_only = re.sub(r"/\*.*?\*/", "", content, flags=re.DOTALL)
                code_only = re.sub(r"//[^\r\n]*", "", code_only)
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

    def adb_qa(self, apk_path: Path, package_name: str) -> AdbQaReport:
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
        passed = launched and len(crash_lines) == 0
        return AdbQaReport(
            device_serial=serial,
            apk_path=str(apk_path),
            installed=True,
            launched=launched,
            crash_lines=crash_lines[:10],
            passed=passed,
            message="ADB smoke launch passed with zero fatal crashes" if passed else "Launch or logcat fatal error detected",
        )
