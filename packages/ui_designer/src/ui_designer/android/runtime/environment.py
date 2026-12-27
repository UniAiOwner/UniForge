"""WS-02: Truthful Android Runtime Environment & Device/Emulator Inspector."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, List, Optional

from ui_designer.android.toolchain_bridge import get_android_engine
from ui_designer.verification.models import AndroidDeviceInfo, RuntimeEnvironmentReport

CommandRunner = Callable[[List[str], int], tuple[int, str, str]]


def _default_runner(cmd: List[str], timeout: int = 10) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", str(exc)


def parse_adb_devices_output(stdout: str) -> List[AndroidDeviceInfo]:
    """Deterministically parse `adb devices -l` output into AndroidDeviceInfo items."""
    devices: List[AndroidDeviceInfo] = []
    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("List of devices") or line.startswith("* "):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial = parts[0]
        state = parts[1] if parts[1] in {"device", "offline", "unauthorized"} else "unknown"
        model: Optional[str] = None
        for token in parts[2:]:
            if token.startswith("model:"):
                model = token.split(":", 1)[1]
        devices.append(
            AndroidDeviceInfo(
                serial=serial,
                state=state,
                is_emulator=serial.startswith("emulator-"),
                model=model,
            )
        )
    return sorted(devices, key=lambda d: d.serial)


_GRADLE_VER_RE = re.compile(r"Gradle\s+(\d+)\.(\d+)(?:\.(\d+))?")
_MIN_COMPAT_GRADLE = (8, 9, 0)
_DEFAULT_GRADLE_CACHE: dict[tuple[str, tuple[int, int, int]], tuple[Optional[str], Optional[str], Optional[str]]] = {}


def _parse_gradle_version(stdout: str) -> Optional[tuple[int, int, int]]:
    m = _GRADLE_VER_RE.search(stdout or "")
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


def discover_gradle_executable(
    runner: CommandRunner = _default_runner,
    *,
    cache_roots: Optional[List[Path]] = None,
    path_executable: Optional[str] = None,
    min_version: tuple[int, int, int] = _MIN_COMPAT_GRADLE,
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Safely discover a compatible Gradle executable from PATH or wrapper dist cache."""
    use_memo = runner is _default_runner and cache_roots is None and path_executable is None
    memo_key = (os.environ.get("PATH", ""), min_version)
    if use_memo and memo_key in _DEFAULT_GRADLE_CACHE:
        return _DEFAULT_GRADLE_CACHE[memo_key]

    candidates: List[tuple[str, Path]] = []
    path_bin = path_executable if path_executable is not None else shutil.which("gradle")
    if path_bin:
        candidates.append(("PATH", Path(path_bin)))

    roots = cache_roots if cache_roots is not None else [Path.home() / ".gradle" / "wrapper" / "dists"]
    cached_bins: List[Path] = []
    for root in roots:
        if root.is_dir():
            cached_bins.extend(root.glob("gradle-*-bin/*/gradle-*/bin/gradle"))
    for p in sorted(cached_bins, reverse=True):
        candidates.append(("WRAPPER_CACHE", p))

    for source, exe in candidates:
        if not exe.is_file() or not os.access(exe, os.X_OK):
            continue
        rc, out, _ = runner([str(exe), "--version"], 10)
        if rc != 0:
            continue
        ver = _parse_gradle_version(out)
        if ver is not None and ver >= min_version:
            found = (str(exe), f"{ver[0]}.{ver[1]}.{ver[2]}", source)
            if use_memo:
                _DEFAULT_GRADLE_CACHE[memo_key] = found
            return found
    if use_memo:
        _DEFAULT_GRADLE_CACHE[memo_key] = (None, None, None)
    return None, None, None


class RuntimeEnvironmentInspector:
    """Inspects host SDK/build tools and connected Android devices without fabricating defaults."""

    def __init__(self, runner: CommandRunner = _default_runner) -> None:
        self._run = runner

    @staticmethod
    def _detect_kotlinc_available() -> bool:
        override = os.environ.get("UNIFORGE_KOTLINC_BIN") or os.environ.get("UNIVERIFY_KOTLINC_BIN")
        if override is not None:
            cand = Path(override.strip())
            return bool(override.strip() and cand.is_file() and os.access(cand, os.X_OK))
        if shutil.which("kotlinc") is not None:
            return True
        for fallback in (
            "/opt/android-studio/plugins/Kotlin/kotlinc/bin/kotlinc",
            "/usr/local/bin/kotlinc",
            "/usr/bin/kotlinc",
        ):
            p = Path(fallback)
            if p.is_file() and os.access(p, os.X_OK):
                return True
        return False

    def inspect(self) -> RuntimeEnvironmentReport:
        tc = get_android_engine().detect_toolchain()
        adb_path = tc.adb_path or shutil.which("adb")
        gradle_path, gradle_ver, gradle_src = discover_gradle_executable(self._run)
        gradle_avail = gradle_path is not None
        kotlinc_avail = self._detect_kotlinc_available()

        sdk_root = tc.android_home or os.environ.get("ANDROID_HOME")
        emulator_avail = False
        if sdk_root:
            emu = Path(sdk_root) / "emulator" / "emulator"
            emulator_avail = emu.is_file()
        if not emulator_avail:
            emulator_avail = shutil.which("emulator") is not None

        adb_ver: Optional[str] = None
        devices: List[AndroidDeviceInfo] = []
        if adb_path:
            rc_v, out_v, _ = self._run([adb_path, "version"], 5)
            if rc_v == 0 and out_v.strip():
                adb_ver = out_v.splitlines()[0].strip()
            rc_d, out_d, _ = self._run([adb_path, "devices", "-l"], 8)
            if rc_d == 0:
                devices = [self._enrich_device(adb_path, dev) for dev in parse_adb_devices_output(out_d)]

        ready = [d.serial for d in devices if d.state == "device"]
        return RuntimeEnvironmentReport(
            java_available=tc.java_home is not None,
            java_version=tc.java_version,
            android_home=sdk_root,
            adb_path=adb_path,
            adb_version=adb_ver,
            gradle_available=gradle_avail,
            gradle_path=gradle_path,
            gradle_version=gradle_ver,
            gradle_source=gradle_src,
            kotlinc_available=kotlinc_avail,
            emulator_available=emulator_avail,
            devices=devices,
            ready_device_serials=ready,
        )

    def _enrich_device(self, adb_path: str, dev: AndroidDeviceInfo) -> AndroidDeviceInfo:
        if dev.state != "device":
            return dev
        api_level: Optional[int] = None
        rc_s, out_s, _ = self._run([adb_path, "-s", dev.serial, "shell", "getprop", "ro.build.version.sdk"], 5)
        if rc_s == 0 and out_s.strip().isdigit():
            api_level = int(out_s.strip())

        rc_r, out_r, _ = self._run([adb_path, "-s", dev.serial, "shell", "getprop", "ro.build.version.release"], 5)
        release = out_r.strip() if rc_r == 0 and out_r.strip() else None

        rc_m, out_m, _ = self._run([adb_path, "-s", dev.serial, "shell", "getprop", "ro.product.manufacturer"], 5)
        mfg = out_m.strip() if rc_m == 0 and out_m.strip() else None

        rc_sz, out_sz, _ = self._run([adb_path, "-s", dev.serial, "shell", "wm", "size"], 5)
        resolution: Optional[str] = None
        if rc_sz == 0:
            m = re.search(r"(\d+x\d+)", out_sz)
            if m:
                resolution = m.group(1)

        rc_dn, out_dn, _ = self._run([adb_path, "-s", dev.serial, "shell", "wm", "density"], 5)
        density: Optional[int] = None
        if rc_dn == 0:
            m_dn = re.search(r"(\d+)", out_dn)
            if m_dn:
                density = int(m_dn.group(1))

        return dev.model_copy(
            update={
                "api_level": api_level,
                "android_release": release,
                "manufacturer": mfg,
                "resolution": resolution,
                "density_dpi": density,
            }
        )
