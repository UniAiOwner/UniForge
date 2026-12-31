"""Roborazzi/Paparazzi Snapshot Engine Detection, Setup, Diff & Verification."""

from __future__ import annotations

import re
import shutil
import subprocess
import tomllib
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageChops
from rich.console import Console

from .screen_blueprint import ScreenBlueprint, _collect_snapshot_pngs, _find_project_root

console = Console()

SCREEN_STUDIO_REFERENCE_TOOLCHAIN: Dict[str, str] = {
    "kotlin": "2.5.0",
    "agp": "9.4.0",
    "gradle": "9.6",
    "jdk": "17",
    "compose_bom": "2026.09.00",
    "compile_sdk": "37",
}


def inspect_screen_studio_toolchain(project_root: Path) -> Dict[str, Any]:
    """Compare statically declared Android build versions with the Screen Studio lane.

    This is an informational, read-only check. It never edits build files, downloads
    dependencies, or proves that a Gradle build will succeed. Build logic hidden in
    convention plugins or computed expressions is reported as unknown.
    """
    root = Path(project_root).resolve()
    catalog: Dict[str, Any] = {}
    catalog_path = root / "gradle" / "libs.versions.toml"
    if catalog_path.is_file():
        try:
            catalog = tomllib.loads(catalog_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            catalog = {}

    build_paths = [root / "build.gradle", root / "build.gradle.kts"]
    build_paths.extend(sorted(root.glob("*/build.gradle")))
    build_paths.extend(sorted(root.glob("*/build.gradle.kts")))
    build_text = "\n".join(
        path.read_text(encoding="utf-8", errors="ignore") for path in build_paths if path.is_file()
    )
    gradle_props = root / "gradle.properties"
    if gradle_props.is_file():
        build_text += "\n" + gradle_props.read_text(encoding="utf-8", errors="ignore")

    versions = catalog.get("versions", {}) if isinstance(catalog.get("versions", {}), dict) else {}
    plugins = catalog.get("plugins", {}) if isinstance(catalog.get("plugins", {}), dict) else {}
    libraries = catalog.get("libraries", {}) if isinstance(catalog.get("libraries", {}), dict) else {}

    def version_value(value: Any) -> Optional[str]:
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            direct = value.get("version")
            if isinstance(direct, str):
                return direct
            if isinstance(direct, dict):
                ref = direct.get("ref")
                if isinstance(ref, str) and isinstance(versions.get(ref), str):
                    return versions[ref]
        return None

    def find_catalog_version(kind: str, identifiers: tuple[str, ...]) -> Optional[str]:
        entries = plugins if kind == "plugin" else libraries
        for alias, entry in entries.items():
            if not isinstance(entry, dict):
                continue
            identity = " ".join(
                str(entry.get(key, "")) for key in ("id", "group", "name", "module")
            ).lower()
            if any(identifier in identity for identifier in identifiers):
                found = version_value(entry)
                if found:
                    return found
        return None

    detected: Dict[str, tuple[Optional[str], str]] = {}

    def direct_plugin_version(plugin_id: str) -> Optional[str]:
        escaped = re.escape(plugin_id)
        patterns = (
            rf"(?:id\s*\(\s*['\"]{escaped}['\"]\s*\)|id\s+['\"]{escaped}['\"]|{escaped})\s+version\s+['\"]([^'\"]+)['\"]",
            rf"(?:id\s*\(\s*['\"]{escaped}['\"]\s*\)|id\s+['\"]{escaped}['\"])\s*\(\s*['\"]([^'\"]+)['\"]\s*\)",
        )
        for pattern in patterns:
            match = re.search(pattern, build_text)
            if match:
                return match.group(1)
        return None

    agp = direct_plugin_version("com.android.application") or direct_plugin_version("com.android.library")
    if not agp:
        agp = find_catalog_version("plugin", ("com.android.application", "com.android.library"))
    if not agp:
        for alias, entry in plugins.items():
            if isinstance(entry, dict) and any(x in str(entry.get("id", "")).lower() for x in ("com.android.application", "com.android.library")):
                agp = version_value(entry)
                if agp:
                    break
    detected["agp"] = (agp, "Gradle plugin declaration or version catalog" if agp else "not statically found")

    kotlin = direct_plugin_version("org.jetbrains.kotlin.android") or direct_plugin_version("org.jetbrains.kotlin.jvm")
    if not kotlin:
        kotlin = find_catalog_version("plugin", ("org.jetbrains.kotlin.android", "org.jetbrains.kotlin.jvm"))
    if not kotlin:
        for alias, entry in plugins.items():
            if isinstance(entry, dict) and "org.jetbrains.kotlin" in str(entry.get("id", "")).lower():
                kotlin = version_value(entry)
                if kotlin:
                    break
    if not kotlin:
        for key in ("kotlin", "kotlin-android", "kotlinAndroid", "kotlin-plugin"):
            if isinstance(versions.get(key), str):
                kotlin = versions[key]
                break
    detected["kotlin"] = (kotlin, "Gradle plugin declaration or version catalog" if kotlin else "not statically found")

    gradle_wrapper = root / "gradle" / "wrapper" / "gradle-wrapper.properties"
    gradle = None
    if gradle_wrapper.is_file():
        wrapper_text = gradle_wrapper.read_text(encoding="utf-8", errors="ignore")
        match = re.search(r"gradle-([0-9]+(?:\.[0-9]+){1,2})(?:-[^/\\]+)?\.(?:zip|all|bin)", wrapper_text)
        if match:
            gradle = match.group(1)
    detected["gradle"] = (gradle, str(gradle_wrapper.relative_to(root)) if gradle else "wrapper version not statically found")

    compose_bom = find_catalog_version("library", ("androidx.compose:compose-bom", "androidx.compose compose-bom"))
    if not compose_bom:
        match = re.search(r"androidx\.compose:compose-bom:([0-9][\w.+-]*)", build_text)
        compose_bom = match.group(1) if match else None
    if not compose_bom:
        for key, value in versions.items():
            if "compose" in key.lower() and "bom" in key.lower() and isinstance(value, str):
                compose_bom = value
                break
    detected["compose_bom"] = (compose_bom, "Compose BOM declaration or version catalog" if compose_bom else "not statically found")

    compile_sdk = None
    sdk_match = re.search(r"compileSdk(?:Version)?\s*(?:=\s*)?(?:\(?\s*)?(\d{2,3})\b", build_text)
    if sdk_match:
        compile_sdk = sdk_match.group(1)
    if not compile_sdk:
        ref_match = re.search(r"compileSdk(?:Version)?\s*=\s*libs\.versions\.([\w.-]+)", build_text)
        if ref_match:
            value = versions.get(ref_match.group(1))
            compile_sdk = str(value) if value is not None else None
    if not compile_sdk:
        for key, value in versions.items():
            if key.lower().replace("-", "") in {"compilesdk", "androidcompilesdk"} and isinstance(value, (str, int)):
                compile_sdk = str(value)
                break
    detected["compile_sdk"] = (compile_sdk, "Android Gradle DSL or version catalog" if compile_sdk else "not statically found")

    jdk = None
    jdk_patterns = (
        r"jvmToolchain\s*\(\s*(\d+)\s*\)",
        r"JavaLanguageVersion\.of\s*\(\s*(\d+)\s*\)",
        r"VERSION_(\d+)\b",
        r"(?:sourceCompatibility|targetCompatibility)\s*=\s*['\"]?(?:VERSION_)?(\d+)\b",
    )
    for pattern in jdk_patterns:
        match = re.search(pattern, build_text)
        if match:
            jdk = match.group(1)
            break
    detected["jdk"] = (jdk, "Java/Kotlin toolchain declaration" if jdk else "toolchain/runtime JDK not statically found")

    components: Dict[str, Dict[str, Any]] = {}
    for key, reference in SCREEN_STUDIO_REFERENCE_TOOLCHAIN.items():
        found, source = detected.get(key, (None, "not statically found"))
        if key == "gradle" and found and re.fullmatch(r"9\.6\.0", found):
            found = "9.6"
        status = "unknown" if found is None else ("compatible" if found == reference else "mismatch")
        components[key] = {"reference": reference, "detected": found, "status": status, "source": source}
    statuses = {item["status"] for item in components.values()}
    overall = "compatible" if statuses == {"compatible"} else ("mismatch" if "mismatch" in statuses else "unknown")
    return {
        "reference_lane": dict(SCREEN_STUDIO_REFERENCE_TOOLCHAIN),
        "status": overall,
        "components": components,
        "mutated_project": False,
        "limitations": [
            "This is a static declaration check, not a Gradle build or runtime compatibility proof.",
            "Convention plugins, generated build logic, environment-selected JDKs, and computed version expressions may be unknown.",
            "A mismatch means the target differs from the pinned Screen Studio reference lane; it does not by itself prove the target project is incompatible.",
        ],
    }


def detect_screenshot_engines(project_root: Path) -> Dict[str, Any]:
    """Detect whether Roborazzi and/or Paparazzi are configured in an Android Gradle project."""
    root = Path(project_root).resolve()
    texts: List[str] = []
    toml = root / "gradle" / "libs.versions.toml"
    if toml.exists():
        texts.append(toml.read_text(encoding="utf-8", errors="ignore"))
    for gradle_file in list(root.glob("build.gradle*")) + list(root.glob("*/build.gradle*")):
        texts.append(gradle_file.read_text(encoding="utf-8", errors="ignore"))
    joined = "\n".join(texts).lower()

    has_roborazzi = "io.github.takahirom.roborazzi" in joined or "roborazzi" in joined
    has_paparazzi = "app.cash.paparazzi" in joined or "paparazzi" in joined
    has_robolectric = "org.robolectric" in joined or "robolectric" in joined
    gradlew = root / "gradlew"
    recommended = "roborazzi" if has_roborazzi else ("paparazzi" if has_paparazzi else "ast")

    return {
        "roborazzi": has_roborazzi,
        "paparazzi": has_paparazzi,
        "robolectric": has_robolectric,
        "recommended": recommended,
        "gradlew": str(gradlew) if gradlew.exists() else None,
        "snapshots": [str(p) for p in _collect_snapshot_pngs(root)],
        "toolchain": inspect_screen_studio_toolchain(root),
    }


def _resolve_gradle_bin(project_root: Path) -> Optional[str]:
    gradlew = project_root / "gradlew"
    if gradlew.exists():
        return str(gradlew)
    return shutil.which("gradle")


def _find_matching_snapshot_tests(project_root: Path, screen_name: str) -> List[str]:
    """Locate snapshot tests that actually invoke the requested top-level composable.

    Merely mentioning a screen in a test name/comment is not enough: the renderer
    must never run an unfiltered suite and then claim its first PNG is this screen.
    """
    if not screen_name:
        return []
    targets: List[str] = []
    for kt in project_root.rglob("*SnapshotTest.kt"):
        if any(p in {".git", ".gradle", "build"} for p in kt.parts):
            continue
        text = kt.read_text(encoding="utf-8", errors="ignore")
        # Remove comments and quoted strings so a mention in prose cannot bind a test.
        code = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.DOTALL)
        code = re.sub(r'"(?:\\.|[^"\\])*"', '""', code)
        if not re.search(rf"\b{re.escape(screen_name)}\s*\(", code):
            continue
        pkg_m = re.search(r"^\s*package\s+([\w.]+)", text, re.MULTILINE)
        cls_m = re.search(r"\bclass\s+(\w+)", code)
        if pkg_m and cls_m:
            targets.append(f"{pkg_m.group(1)}.{cls_m.group(1)}")
    return targets


def _find_capture_snapshot_tests(project_root: Path, screen_name: str) -> List[str]:
    """Find tests that invoke this screen and opt into the explicit file capture contract."""
    targets: List[str] = []
    matched_classes = set(_find_matching_snapshot_tests(project_root, screen_name))
    for kt in project_root.rglob("*SnapshotTest.kt"):
        if any(p in {".git", ".gradle", "build"} for p in kt.parts):
            continue
        text = kt.read_text(encoding="utf-8", errors="ignore")
        if not re.search(r'System\.getenv\s*\(\s*"UNIFORGE_SCREEN_STUDIO_OUTPUT"\s*\)', text):
            continue
        cls_m = re.search(r"\bclass\s+(\w+)", re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.DOTALL))
        if not cls_m:
            continue
        pkg_m = re.search(r"^\s*package\s+([\w.]+)", text, re.MULTILINE)
        if pkg_m:
            qualified = f"{pkg_m.group(1)}.{cls_m.group(1)}"
            if qualified in matched_classes:
                targets.append(qualified)
    return sorted(set(targets))


def _find_all_snapshot_tests(project_root: Path) -> List[str]:
    """List explicit snapshot test classes for safe project-wide verification."""
    targets: List[str] = []
    for kt in project_root.rglob("*SnapshotTest.kt"):
        if any(p in {".git", ".gradle", "build"} for p in kt.parts):
            continue
        text = kt.read_text(encoding="utf-8", errors="ignore")
        if "@Ignore" in text or "Template" in text:
            continue
        pkg_m = re.search(r"^\s*package\s+([\w.]+)", text, re.MULTILINE)
        cls_m = re.search(r"\bclass\s+(\w+)", text)
        if pkg_m and cls_m:
            targets.append(f"{pkg_m.group(1)}.{cls_m.group(1)}")
    return sorted(set(targets))


def _run_gradle_screenshot_task(
    project_root: Path,
    engine: str,
    mode: str = "record",
    screen_name: str = "",
    no_daemon: bool = False,
    allow_all_tests: bool = False,
    profile: Optional[Dict[str, Any]] = None,
    theme: Optional[str] = None,
) -> Any:
    """Execute a screen-bound Gradle task, failing closed without a matching test.

    Returned PNGs are only files created or changed by this invocation. Existing
    baselines are never returned as if they were a fresh render. Capture mode
    returns ``(ok, message, paths, metadata)``; record/verify return three items.
    """
    def result(ok: bool, message: str, paths: List[Path], metadata: Optional[Dict[str, Any]] = None) -> Any:
        if mode == "capture":
            return ok, message, paths, metadata or {
                "profile": profile,
                "theme": theme,
                "adapter_claims_profile_applied": False if profile else None,
                "adapter_claims_theme_applied": False if theme else None,
                "status_bar_inset_dp": profile.get("status_bar_inset_dp") if profile else None,
                "navigation_bar_inset_dp": profile.get("navigation_bar_inset_dp") if profile else None,
                "insets_verified": False,
            }
        return ok, message, paths

    gradle_bin = _resolve_gradle_bin(project_root)
    if not gradle_bin:
        return result(False, "Gradle wrapper (./gradlew) not found in project root.", [])

    eng = engine.lower()
    if mode == "capture" and eng != "roborazzi":
        return result(False, "Native Screen Studio capture currently requires Roborazzi + Robolectric; Paparazzi is verify-only.", [])
    if eng == "roborazzi":
        task = "recordRoborazziDebug" if mode == "record" else "verifyRoborazziDebug"
        if mode == "capture":
            task = "testDebugUnitTest"
    elif eng == "paparazzi":
        task = "recordPaparazziDebug" if mode == "record" else "verifyPaparazziDebug"
    else:
        return result(False, f"Unsupported Gradle screenshot engine: {engine}", [])

    if mode not in {"record", "verify", "capture"}:
        return result(False, f"Unsupported screenshot task mode: {mode}", [])
    matching_tests = (
        _find_capture_snapshot_tests(project_root, screen_name)
        if mode == "capture"
        else _find_matching_snapshot_tests(project_root, screen_name)
        if screen_name
        else (_find_all_snapshot_tests(project_root) if allow_all_tests and mode == "verify" else [])
    )
    if not matching_tests:
        target = f"{screen_name!r}" if screen_name else "any screen"
        hint = " and capture-output contract" if mode == "capture" else ""
        return result(False, f"No eligible snapshot test found for {target}{hint}; refusing to run an unfiltered Gradle task.", [])

    capture_path: Optional[Path] = None
    run_env = None
    capture_metadata: Dict[str, Any] = {
        "adapter_claims_profile_applied": False,
        "adapter_claims_theme_applied": False,
    }
    if mode == "capture":
        if not screen_name:
            return result(False, "A specific screen name is required for native capture.", [])
        run_id = uuid.uuid4().hex
        capture_path = project_root / "build" / "outputs" / "screen-studio" / screen_name / f"{run_id}.png"
        capture_path.parent.mkdir(parents=True, exist_ok=True)

    before: Dict[Path, Tuple[int, int]] = {}
    for snap in _collect_snapshot_pngs(project_root, screen_name=screen_name):
        try:
            stat = snap.stat()
            before[snap.resolve()] = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            continue

    def _resolve_module_tasks(base_task: str, test_classes: List[str]) -> List[str]:
        if ":" in base_task:
            return [base_task]
        tasks: List[str] = []
        target_set = set(test_classes)
        for kt in project_root.rglob("*SnapshotTest.kt"):
            if any(p in {".git", ".gradle", "build"} for p in kt.parts):
                continue
            source = kt.read_text(encoding="utf-8", errors="ignore")
            code = re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.DOTALL)
            class_match = re.search(r"\bclass\s+(\w+)", code)
            package_match = re.search(r"^\s*package\s+([\w.]+)", source, re.MULTILINE)
            if not (class_match and package_match):
                continue
            fqcn = f"{package_match.group(1)}.{class_match.group(1)}"
            if fqcn not in target_set:
                continue
            cur = kt.parent
            while cur != project_root and cur != cur.parent:
                if (cur / "build.gradle.kts").is_file() or (cur / "build.gradle").is_file():
                    mod_path = ":" + ":".join(cur.relative_to(project_root).parts)
                    scoped = f"{mod_path}:{base_task}"
                    if scoped not in tasks:
                        tasks.append(scoped)
                    break
                cur = cur.parent
        return tasks or [base_task]

    cmd = [gradle_bin, *_resolve_module_tasks(task, matching_tests)]
    if no_daemon:
        cmd.append("--no-daemon")
    if mode == "capture":
        cmd.append("--rerun-tasks")
        if eng == "roborazzi":
            cmd.append("-Droborazzi.test.record=true")
    for test_cls in matching_tests:
        cmd.extend(["--tests", test_cls])
    try:
        import os

        run_env = os.environ.copy()
        if capture_path is not None:
            run_env["UNIFORGE_SCREEN_STUDIO_OUTPUT"] = str(capture_path)
            if profile:
                run_env["UNIFORGE_SCREEN_STUDIO_PROFILE"] = str(profile.get("name", "custom"))
                for key in (
                    "width_dp",
                    "height_dp",
                    "density",
                    "font_scale",
                    "status_bar_inset_dp",
                    "navigation_bar_inset_dp",
                ):
                    value = profile.get(key)
                    if value is not None:
                        run_env[f"UNIFORGE_SCREEN_STUDIO_{key.upper()}"] = str(value)
            if theme:
                run_env["UNIFORGE_SCREEN_STUDIO_THEME"] = theme
            # Tests must explicitly opt in after consuming these vars and applying
            # configuration to Compose content; otherwise the profile is unknown.
            run_env["UNIFORGE_SCREEN_STUDIO_APPLIES_PROFILE"] = "false"
            run_env["UNIFORGE_SCREEN_STUDIO_APPLIES_THEME"] = "false"
            run_env["UNIFORGE_SCREEN_STUDIO_APPLIES_INSETS"] = "false"
            eligible = set(_find_capture_snapshot_tests(project_root, screen_name))
            test_texts = []
            for kt in project_root.rglob("*SnapshotTest.kt"):
                if any(p in {".git", ".gradle", "build"} for p in kt.parts):
                    continue
                source = kt.read_text(encoding="utf-8", errors="ignore")
                code = re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.DOTALL)
                class_match = re.search(r"\bclass\s+(\w+)", code)
                package_match = re.search(r"^\s*package\s+([\w.]+)", source, re.MULTILINE)
                if class_match and package_match and f"{package_match.group(1)}.{class_match.group(1)}" in eligible:
                    test_texts.append(code)
            if any(re.search(r'System\.getenv\s*\(\s*"UNIFORGE_SCREEN_STUDIO_APPLIES_PROFILE"\s*\)', t) for t in test_texts):
                run_env["UNIFORGE_SCREEN_STUDIO_APPLIES_PROFILE"] = "true"
            if any(re.search(r'System\.getenv\s*\(\s*"UNIFORGE_SCREEN_STUDIO_APPLIES_THEME"\s*\)', t) for t in test_texts):
                run_env["UNIFORGE_SCREEN_STUDIO_APPLIES_THEME"] = "true"
            if any(re.search(r'System\.getenv\s*\(\s*"UNIFORGE_SCREEN_STUDIO_APPLIES_INSETS"\s*\)', t) for t in test_texts):
                run_env["UNIFORGE_SCREEN_STUDIO_APPLIES_INSETS"] = "true"
        proc = subprocess.run(
            cmd,
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=300,
            env=run_env,
        )
        out_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        if mode == "capture":
            if proc.returncode != 0:
                return result(False, out_text.strip(), [])
            if capture_path is None or not capture_path.is_file() or capture_path.stat().st_size == 0:
                return result(False, out_text.strip() + "\nMatched test did not write the requested Screen Studio PNG.", [])
            try:
                with Image.open(capture_path) as captured:
                    captured.verify()
            except Exception as exc:
                capture_path.unlink(missing_ok=True)
                return result(False, out_text.strip() + f"\nCapture output is not a valid image: {exc}", [])
            applied_profile = run_env.get("UNIFORGE_SCREEN_STUDIO_APPLIES_PROFILE") == "true"
            applied_theme = run_env.get("UNIFORGE_SCREEN_STUDIO_APPLIES_THEME") == "true"
            applied_insets = run_env.get("UNIFORGE_SCREEN_STUDIO_APPLIES_INSETS") == "true"
            capture_metadata = {
                "profile": profile,
                "theme": theme,
                "adapter_claims_profile_applied": applied_profile if profile else None,
                "adapter_claims_theme_applied": applied_theme if theme else None,
                "status_bar_inset_dp": profile.get("status_bar_inset_dp") if profile else None,
                "navigation_bar_inset_dp": profile.get("navigation_bar_inset_dp") if profile else None,
                "insets_verified": applied_insets,
            }
            return result(True, out_text.strip(), [capture_path], capture_metadata)
        all_snaps = _collect_snapshot_pngs(project_root, screen_name=screen_name)
        fresh: List[Path] = []
        for snap in all_snaps:
            try:
                stat = snap.stat()
                signature = (stat.st_mtime_ns, stat.st_size)
                if before.get(snap.resolve()) != signature:
                    fresh.append(snap)
            except OSError:
                continue
        if proc.returncode != 0:
            return result(False, out_text.strip(), fresh)
        if mode == "record" and not fresh:
            return result(False, (out_text.strip() + "\nNo fresh snapshot was produced by the matched test."), [])
        if mode == "verify" and not all_snaps:
            return result(False, (out_text.strip() + "\nNo screen-associated baseline snapshot exists to verify."), [])
        return result(True, out_text.strip(), fresh)
    except Exception as exc:
        return result(False, str(exc), [])


def diff_screen_images(
    reference_path: Path,
    actual_path: Path,
    diff_out_path: Optional[Path] = None,
    threshold: int = 18,
    normalize_aspect: bool = True,
) -> Dict[str, Any]:
    """Compare two UI images with DPI/aspect normalization and emit a visual diff heatmap PNG."""
    ref_p = Path(reference_path).resolve()
    act_p = Path(actual_path).resolve()
    with Image.open(ref_p) as ref_im, Image.open(act_p) as act_im:
        act_rgb = act_im.convert("RGB")
        ref_rgb = ref_im.convert("RGB")
        resized = ref_rgb.size != act_rgb.size
        if resized:
            if normalize_aspect and ref_rgb.size[0] > 0 and ref_rgb.size[1] > 0:
                scale = min(act_rgb.size[0] / ref_rgb.size[0], act_rgb.size[1] / ref_rgb.size[1])
                scaled_w = max(1, int(round(ref_rgb.size[0] * scale)))
                scaled_h = max(1, int(round(ref_rgb.size[1] * scale)))
                fitted = ref_rgb.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
                canvas = Image.new("RGB", act_rgb.size, (0, 0, 0))
                canvas.paste(fitted, ((act_rgb.size[0] - scaled_w) // 2, (act_rgb.size[1] - scaled_h) // 2))
                ref_rgb = canvas
            else:
                ref_rgb = ref_rgb.resize(act_rgb.size, Image.Resampling.LANCZOS)

        diff = ImageChops.difference(ref_rgb, act_rgb)
        diff_data = list(diff.get_flattened_data() if hasattr(diff, "get_flattened_data") else diff.getdata())
        act_data = list(act_rgb.get_flattened_data() if hasattr(act_rgb, "get_flattened_data") else act_rgb.getdata())
        total = len(diff_data)
        changed = 0
        heat_pixels: List[Tuple[int, int, int]] = []
        for (dr, dg, db), (ar, ag, ab) in zip(diff_data, act_data):
            if max(dr, dg, db) > threshold:
                changed += 1
                heat_pixels.append((255, 36, 96))
            else:
                heat_pixels.append((int(ar * 0.45), int(ag * 0.45), int(ab * 0.45)))

        match_pct = round(100.0 * (total - changed) / max(1, total), 2)
        saved_diff: Optional[str] = None
        if diff_out_path is not None:
            dp = Path(diff_out_path).resolve()
            dp.parent.mkdir(parents=True, exist_ok=True)
            heat = Image.new("RGB", act_rgb.size)
            heat.putdata(heat_pixels)
            heat.save(dp, format="PNG")
            saved_diff = str(dp)

        return {
            "reference": str(ref_p),
            "actual": str(act_p),
            "width": act_rgb.size[0],
            "height": act_rgb.size[1],
            "resized_reference": resized,
            "total_pixels": total,
            "changed_pixels": changed,
            "match_percent": match_pct,
            "passed": match_pct >= 95.0,
            "diff_image": saved_diff,
        }


def build_screen_audit(bp: ScreenBlueprint, out_image: Optional[Path] = None) -> Dict[str, Any]:
    """Generate structured AI-readable layout & accessibility audit telemetry for a ScreenBlueprint."""
    touch_issues = [n.name for n in bp.nodes if not n.has_48dp_ok]
    img_size: Optional[List[int]] = None
    if out_image and Path(out_image).exists():
        with Image.open(out_image) as im:
            img_size = [im.size[0], im.size[1]]
    return {
        "screen_name": bp.screen_name,
        "source_path": bp.source_path,
        "nodes_count": len(bp.nodes),
        "touch_48dp_issues": touch_issues,
        "touch_48dp_ok": len(touch_issues) == 0,
        "preview_functions": bp.preview_functions,
        "sheets": bp.sheets,
        "nav_targets": bp.nav_targets,
        "real_snapshots_count": len(bp.real_snapshots),
        "image_size": img_size,
        "theme_tokens": bp.theme_tokens,
    }


def verify_screen_snapshots(target_path: Path, engine: str = "auto") -> Dict[str, Any]:
    """Run Roborazzi or Paparazzi visual regression verification on an Android project."""
    tp = Path(target_path).resolve()
    root = _find_project_root(tp) if tp.is_file() else tp
    info = detect_screenshot_engines(root)

    chosen = engine.lower()
    if chosen == "auto":
        chosen = info["recommended"] if info["recommended"] in {"roborazzi", "paparazzi"} else ""
    if not chosen:
        return {
            "ok": False,
            "engine": "none",
            "message": "Neither Roborazzi nor Paparazzi is configured. Run `uniforge screen-setup` first.",
            "snapshots": info["snapshots"],
        }

    screen_name = tp.stem if tp.is_file() else ""
    ok, output, fresh = _run_gradle_screenshot_task(
        root, engine=chosen, mode="verify", screen_name=screen_name, allow_all_tests=not bool(screen_name)
    )
    snaps = _collect_snapshot_pngs(root, screen_name=screen_name)
    return {
        "ok": ok,
        "engine": chosen,
        "message": "Visual regression verification passed." if ok else "Visual regression verification failed.",
        "output": output[-2000:],
        "snapshots": [str(s) for s in snaps],
        "fresh_actuals": [str(s) for s in fresh],
    }


def setup_screenshot_engine(project_root: Path, engine: str = "roborazzi", write: bool = True) -> Dict[str, Any]:
    """Bootstrap Roborazzi or Paparazzi in an Android Gradle project (idempotent)."""
    root = Path(project_root).resolve()
    eng = engine.lower()
    if eng not in {"roborazzi", "paparazzi"}:
        raise ValueError(f"Unsupported engine '{engine}'. Choose 'roborazzi' or 'paparazzi'.")

    toml_path = root / "gradle" / "libs.versions.toml"
    app_gradle = root / "app" / "build.gradle.kts"
    changes: List[str] = []

    namespace = "com.example.app"
    if app_gradle.exists():
        ns_match = re.search(r'namespace\s*=\s*"([^"]+)"', app_gradle.read_text(encoding="utf-8", errors="ignore"))
        if ns_match:
            namespace = ns_match.group(1)

    if toml_path.exists():
        toml_text = toml_path.read_text(encoding="utf-8")
        new_toml = toml_text
        if eng == "roborazzi":
            new_toml = _inject_missing_toml_entries(new_toml, "versions", ['roborazzi = "1.43.1"', 'robolectric = "4.14.1"'])
            new_toml = _inject_missing_toml_entries(
                new_toml,
                "libraries",
                [
                    'roborazzi = { group = "io.github.takahirom.roborazzi", name = "roborazzi", version.ref = "roborazzi" }',
                    'roborazzi-compose = { group = "io.github.takahirom.roborazzi", name = "roborazzi-compose", version.ref = "roborazzi" }',
                    'roborazzi-junit-rule = { group = "io.github.takahirom.roborazzi", name = "roborazzi-junit-rule", version.ref = "roborazzi" }',
                    'robolectric = { group = "org.robolectric", name = "robolectric", version.ref = "robolectric" }',
                ],
            )
            new_toml = _inject_missing_toml_entries(
                new_toml, "plugins", ['roborazzi = { id = "io.github.takahirom.roborazzi", version.ref = "roborazzi" }']
            )
        elif eng == "paparazzi":
            new_toml = _inject_missing_toml_entries(new_toml, "versions", ['paparazzi = "1.3.5"'])
            new_toml = _inject_missing_toml_entries(
                new_toml, "libraries", ['paparazzi = { group = "app.cash.paparazzi", name = "paparazzi", version.ref = "paparazzi" }']
            )
            new_toml = _inject_missing_toml_entries(
                new_toml, "plugins", ['paparazzi = { id = "app.cash.paparazzi", version.ref = "paparazzi" }']
            )
        if new_toml != toml_text:
            changes.append(str(toml_path))
            if write:
                toml_path.write_text(new_toml, encoding="utf-8")

    if app_gradle.exists():
        g_text = app_gradle.read_text(encoding="utf-8")
        new_g = g_text
        plugin_line = f"    alias(libs.plugins.{eng})"
        if f"plugins.{eng}" not in new_g and "plugins {" in new_g:
            new_g = new_g.replace("plugins {\n", f"plugins {{\n{plugin_line}\n", 1)
        if eng == "roborazzi":
            if "isIncludeAndroidResources" not in new_g and "android {" in new_g:
                new_g = new_g.replace(
                    "android {\n",
                    "android {\n    testOptions { unitTests { isIncludeAndroidResources = true } }\n",
                    1,
                )
            dep_lines = [
                "    testImplementation(libs.robolectric)",
                "    testImplementation(libs.roborazzi)",
                "    testImplementation(libs.roborazzi.compose)",
                "    testImplementation(libs.roborazzi.junit.rule)",
                '    testImplementation("androidx.compose.ui:ui-test-junit4")',
            ]
            missing_deps = [d for d in dep_lines if d.strip() not in new_g]
            if missing_deps and "dependencies {" in new_g:
                new_g = new_g.replace("dependencies {\n", "dependencies {\n" + "\n".join(missing_deps) + "\n", 1)
            elif missing_deps:
                new_g = new_g.rstrip() + "\n\ndependencies {\n" + "\n".join(missing_deps) + "\n}\n"
        elif eng == "paparazzi":
            dep_lines = [
                "    testImplementation(libs.paparazzi)",
                '    testImplementation("androidx.compose.ui:ui-test-junit4")',
            ]
            missing_deps = [d for d in dep_lines if d.strip() not in new_g]
            if missing_deps and "dependencies {" in new_g:
                new_g = new_g.replace("dependencies {\n", "dependencies {\n" + "\n".join(missing_deps) + "\n", 1)
            elif missing_deps:
                new_g = new_g.rstrip() + "\n\ndependencies {\n" + "\n".join(missing_deps) + "\n}\n"
        if new_g != g_text:
            changes.append(str(app_gradle))
            if write:
                app_gradle.write_text(new_g, encoding="utf-8")

    test_dir = root / "app" / "src" / "test" / "java" / Path(*namespace.split("."))
    starter_name = "ScreenSnapshotTest.kt" if eng == "roborazzi" else "PaparazziScreenSnapshotTest.kt"
    starter_path = test_dir / starter_name
    if not starter_path.exists():
        changes.append(str(starter_path))
        if write:
            test_dir.mkdir(parents=True, exist_ok=True)
            starter_path.write_text(_starter_snapshot_test(namespace, eng), encoding="utf-8")

    return {
        "engine": eng,
        "project_root": str(root),
        "namespace": namespace,
        "written": write,
        "changed_files": changes,
        "starter_test": str(starter_path),
    }


def _inject_toml_entries(text: str, versions: List[str], libraries: List[str], plugins: List[str]) -> str:
    for header, items in (("[versions]", versions), ("[libraries]", libraries), ("[plugins]", plugins)):
        if not items:
            continue
        block = "\n".join(items)
        if header in text:
            text = text.replace(f"{header}\n", f"{header}\n{block}\n", 1)
        else:
            text = text.rstrip() + f"\n\n{header}\n{block}\n"
    return text


def _inject_missing_toml_entries(text: str, section: str, entries: List[str]) -> str:
    """Add only absent keys to a TOML table while retaining existing version choices."""
    header = f"[{section}]"
    if header not in text:
        return text.rstrip() + f"\n\n{header}\n" + "\n".join(entries) + "\n"

    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == header)
    end = start + 1
    while end < len(lines) and not re.match(r"^\s*\[[^]]+\]\s*$", lines[end]):
        end += 1
    existing = {
        m.group(1).strip().strip('"\'')
        for line in lines[start + 1 : end]
        if (m := re.match(r"^\s*([\w.-]+)\s*=", line))
    }
    missing = [entry for entry in entries if entry.split("=", 1)[0].strip() not in existing]
    if missing:
        lines[end:end] = missing
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def _starter_snapshot_test(namespace: str, engine: str) -> str:
    if engine == "roborazzi":
        return f"""package {namespace}

import org.junit.Ignore
import org.junit.Test

@Ignore("Template only: bind the real target Composable and fixed UI state before enabling")
class ScreenSnapshotTestTemplate {{
    @Test
    fun bindTargetComposableAndCapture() {{
        // TODO: import and invoke the real screen Composable inside setContent.
        // For native capture, write a PNG to System.getenv("UNIFORGE_SCREEN_STUDIO_OUTPUT").
        // This placeholder intentionally produces no screenshot and is not auto-selected.
    }}
}}
"""
    return f"""package {namespace}

import org.junit.Ignore
import org.junit.Test

@Ignore("Template only: bind the real target Composable and fixed UI state before enabling")
class PaparazziScreenSnapshotTestTemplate {{
    @Test
    fun bindTargetComposableAndCapture() {{
        // TODO: import and invoke the real screen Composable in a Paparazzi snapshot.
        // Paparazzi is currently available for verify only; native capture uses Roborazzi.
        // This placeholder intentionally produces no screenshot and is not auto-selected.
    }}
}}
"""


