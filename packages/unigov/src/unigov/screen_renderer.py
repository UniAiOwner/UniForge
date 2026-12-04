"""UniForge Screen Studio v3: Roborazzi + Paparazzi + Compose @Preview + UiState-Aware Simulator."""

import base64
import html
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageChops, ImageDraw, ImageFont
from rich.console import Console

console = Console()


@dataclass
class ScreenComponentNode:
    name: str
    kind: str  # topbar, search, hero_cta, action_grid, metrics_row, list_feed, card, bottom_bar
    labels: List[str] = field(default_factory=list)
    actions: List[str] = field(default_factory=list)
    target_screen: Optional[str] = None
    has_48dp_ok: bool = True
    source_file: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "labels": self.labels,
            "actions": self.actions,
            "target_screen": self.target_screen,
            "has_48dp_ok": self.has_48dp_ok,
            "source_file": self.source_file,
        }


@dataclass
class ScreenBlueprint:
    screen_name: str
    source_path: str
    project_root: str
    theme_tokens: Dict[str, str] = field(default_factory=dict)
    ui_state_defaults: Dict[str, str] = field(default_factory=dict)
    preview_functions: List[str] = field(default_factory=list)
    nodes: List[ScreenComponentNode] = field(default_factory=list)
    sheets: List[str] = field(default_factory=list)
    nav_targets: List[str] = field(default_factory=list)
    sibling_screens: List[str] = field(default_factory=list)
    real_snapshots: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "screen_name": self.screen_name,
            "source_path": self.source_path,
            "project_root": self.project_root,
            "theme_tokens": self.theme_tokens,
            "ui_state_defaults": self.ui_state_defaults,
            "preview_functions": self.preview_functions,
            "nodes": [n.to_dict() for n in self.nodes],
            "sheets": self.sheets,
            "nav_targets": self.nav_targets,
            "sibling_screens": self.sibling_screens,
            "real_snapshots": self.real_snapshots,
        }


def _find_project_root(screen_path: Path) -> Path:
    cur = screen_path.resolve().parent
    for _ in range(10):
        if (cur / "settings.gradle.kts").exists() or (cur / "settings.gradle").exists() or (cur / ".unigov").exists():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return screen_path.resolve().parent


def extract_theme_tokens(project_root: Path) -> Dict[str, str]:
    """Extract Color(0xAARRGGBB) tokens from theme/Color.kt if present."""
    tokens = {
        "primary": "#00897B",
        "secondary": "#3949AB",
        "purple": "#8E24AA",
        "warning": "#F59E0B",
        "critical": "#E11D48",
        "success": "#16A34A",
        "bg_light": "#F8FAFC",
        "surface_light": "#FFFFFF",
        "bg_dark": "#070B0E",
        "surface_dark": "#0F171E",
    }
    for kt in project_root.rglob("Color.kt"):
        text = kt.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"val\s+(\w+)\s*=\s*Color\(0x([0-9A-Fa-f]{8})\)", text):
            name = m.group(1).lower()
            hex_rgb = "#" + m.group(2)[2:]
            if "primary" in name or "teal" in name:
                tokens["primary"] = hex_rgb
            elif "secondary" in name or "indigo" in name:
                tokens["secondary"] = hex_rgb
            elif "warning" in name or "amber" in name:
                tokens["warning"] = hex_rgb
            elif "critical" in name or "error" in name or "red" in name:
                tokens["critical"] = hex_rgb
            elif "success" in name or "green" in name:
                tokens["success"] = hex_rgb
            elif "darkbackground" in name:
                tokens["bg_dark"] = hex_rgb
            elif "darksurface" in name and "elevated" not in name:
                tokens["surface_dark"] = hex_rgb
            elif "lightbackground" in name:
                tokens["bg_light"] = hex_rgb
        break
    return tokens


def _extract_ui_state_defaults(screen_path: Path, text: str) -> Dict[str, str]:
    """Extract default string/numeric values from matching *UiState.kt files."""
    defaults: Dict[str, str] = {}
    state_files = list(screen_path.parent.glob("*UiState.kt"))
    for sf in state_files:
        stext = sf.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"val\s+(\w+)\s*:\s*(?:String|Int|Long|Boolean)\s*=\s*(\"[^\"]*\"|\d+L?|true|false)", stext):
            defaults[m.group(1)] = m.group(2).strip('"')
    return defaults


def _classify_node_kind(name: str) -> str:
    low = name.lower()
    if "topbar" in low or "header" in low or "contextbar" in low:
        return "topbar"
    if "search" in low or "scanbar" in low:
        return "search"
    if "hero" in low or "greeting" in low:
        return "hero_cta"
    if "actiongrid" in low or "quickaction" in low or "actionbar" in low:
        return "action_grid"
    if "metric" in low or "pulse" in low or "summary" in low or "bento" in low or "overview" in low or "dual" in low:
        return "metrics_row"
    if "feed" in low or "list" in low or "queue" in low or "ranking" in low or "trend" in low or "top" in low:
        return "list_feed"
    if "bottombar" in low or "navrail" in low:
        return "bottom_bar"
    return "card"


def _extract_strings(text: str, limit: int = 8) -> List[str]:
    found: List[str] = []
    for m in re.finditer(r'(?:text\s*=\s*|Text\(\s*|label\s*=\s*|title\s*=\s*|placeholder\s*=\s*)"([^"\\]{2,48})"', text):
        val = m.group(1).strip()
        if val and not val.startswith(("$", "{", "http")) and val not in found:
            found.append(val)
            if len(found) >= limit:
                break
    return found


def _build_component_index(project_root: Path) -> Dict[str, Path]:
    idx: Dict[str, Path] = {}
    for kt in project_root.rglob("*.kt"):
        if any(p in {"build", ".gradle", ".git"} for p in kt.parts):
            continue
        idx[kt.stem] = kt
    return idx


def extract_screen_blueprint(screen_path: Path) -> ScreenBlueprint:
    """Parse Screen.kt + *UiState.kt + child components + theme/Color.kt into a ScreenBlueprint."""
    sp = Path(screen_path).resolve()
    text = sp.read_text(encoding="utf-8", errors="ignore")
    project_root = _find_project_root(sp)
    tokens = extract_theme_tokens(project_root)
    ui_defaults = _extract_ui_state_defaults(sp, text)
    comp_index = _build_component_index(project_root)

    comp_match = re.search(r"@Composable\s*(?:private\s+|internal\s+)?fun\s+(\w+)", text)
    screen_name = comp_match.group(1) if comp_match else sp.stem
    preview_funcs = re.findall(r"@Preview[^\n]*\n\s*(?:@Composable\s*\n\s*)?(?:private\s+|internal\s+)?fun\s+(\w+)", text)

    sheets = sorted(set(re.findall(r"(\w+Sheet|ModalBottomSheet|AlertDialog)\s*\(", text)))
    nav_targets = sorted(set(re.findall(r"onNavigateTo(\w+)", text)))
    sibling_screens = sorted(k for k in comp_index if k.endswith("Screen") and k != sp.stem)

    nodes: List[ScreenComponentNode] = []
    seen_calls: set[str] = set()
    skip_calls = {
        "Scaffold", "Column", "Row", "Box", "BoxWithConstraints", "Surface", "Spacer",
        "LazyColumn", "remember", "mutableStateOf", "rememberScrollState", "SnackbarHost",
        "SnackbarHostState", "rememberCoroutineScope", "CircularProgressIndicator", "Text",
        "Icon", "Button", "OutlinedButton", "IconButton", "Divider", "HorizontalDivider",
    }

    for m in re.finditer(r"\b([A-Z][A-Za-z0-9_]+)\s*\(", text):
        call = m.group(1)
        if call in skip_calls or call == screen_name or call.endswith("Sheet") or call in seen_calls:
            continue
        if (
            call in comp_index
            or call in {"LazyRow", "ModalBottomSheet", "AlertDialog"}
            or any(k in call.lower() for k in ("bar", "card", "grid", "row", "feed", "section", "header", "queue", "balance"))
        ):
            seen_calls.add(call)
            child_file = comp_index.get(call)
            child_text = child_file.read_text(encoding="utf-8", errors="ignore") if child_file else ""
            labels = _extract_strings(child_text) if child_text else []
            actions = sorted(set(re.findall(r"\bon([A-Z]\w+)\s*=", child_text or text)))[:6]
            has_48dp = ("48.dp" in child_text or "MinTouchTarget" in child_text or "IconButton" not in child_text)
            nodes.append(
                ScreenComponentNode(
                    name=call,
                    kind=_classify_node_kind(call),
                    labels=labels or [re.sub(r"([a-z])([A-Z])", r"\1 \2", call)],
                    actions=actions,
                    target_screen=next((t for t in nav_targets if t.lower() in call.lower()), None),
                    has_48dp_ok=has_48dp,
                    source_file=str(child_file.relative_to(project_root)) if child_file else sp.name,
                )
            )

    if not nodes:
        labels = _extract_strings(text, limit=10)
        nodes.append(
            ScreenComponentNode(
                name=screen_name,
                kind="card",
                labels=labels or [screen_name],
                actions=nav_targets,
                source_file=sp.name,
            )
        )

    real_snaps: List[Dict[str, str]] = []
    for snap in _collect_snapshot_pngs(project_root, screen_name)[:6]:
        try:
            b64 = base64.b64encode(snap.read_bytes()).decode("ascii")
            real_snaps.append({"name": snap.stem, "path": str(snap), "data_uri": f"data:image/png;base64,{b64}"})
        except Exception:
            continue

    return ScreenBlueprint(
        screen_name=screen_name,
        source_path=str(sp),
        project_root=str(project_root),
        theme_tokens=tokens,
        ui_state_defaults=ui_defaults,
        preview_functions=preview_funcs,
        nodes=nodes,
        sheets=sheets,
        nav_targets=nav_targets,
        sibling_screens=sibling_screens,
        real_snapshots=real_snaps,
    )


def _collect_snapshot_pngs(project_root: Path, screen_name: str = "") -> List[Path]:
    """Find Roborazzi/Paparazzi snapshot PNGs in the Android project, prioritizing matching screen_name."""
    candidates: List[Path] = []
    skip_dirs = {".git", ".gradle", "intermediates", "tmp"}
    for png in project_root.rglob("*.png"):
        rel_parts = png.relative_to(project_root).parts
        if any(part in skip_dirs for part in rel_parts):
            continue
        low_path = str(png).lower()
        if any(k in low_path for k in ("roborazzi", "paparazzi", "snapshots", "screenshots", "golden")):
            if "_compare" in png.name.lower() or "_actual" in png.name.lower():
                continue
            candidates.append(png)
    if screen_name:
        key = screen_name.lower().replace("screen", "")
        candidates.sort(key=lambda p: (0 if key and key in p.stem.lower() else 1, -p.stat().st_mtime))
    else:
        candidates.sort(key=lambda p: -p.stat().st_mtime)
    return candidates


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
    }


def _resolve_gradle_bin(project_root: Path) -> Optional[str]:
    gradlew = project_root / "gradlew"
    if gradlew.exists():
        return str(gradlew)
    return shutil.which("gradle")


def _find_matching_snapshot_tests(project_root: Path, screen_name: str) -> List[str]:
    """Locate JVM snapshot test classes referencing screen_name for fast --tests filtering."""
    if not screen_name:
        return []
    key = screen_name.replace("Screen", "").strip()
    targets: List[str] = []
    for kt in project_root.rglob("*SnapshotTest.kt"):
        if any(p in {".git", ".gradle", "build"} for p in kt.parts):
            continue
        text = kt.read_text(encoding="utf-8", errors="ignore")
        if screen_name in text or (key and key in text):
            pkg_m = re.search(r"^\s*package\s+([\w.]+)", text, re.MULTILINE)
            cls_m = re.search(r"class\s+(\w+)", text)
            if pkg_m and cls_m:
                targets.append(f"{pkg_m.group(1)}.{cls_m.group(1)}")
    return targets


def _run_gradle_screenshot_task(
    project_root: Path,
    engine: str,
    mode: str = "record",
    screen_name: str = "",
    no_daemon: bool = False,
) -> Tuple[bool, str, List[Path]]:
    """Execute Roborazzi or Paparazzi Gradle task (record or verify) with optional --tests filter."""
    gradle_bin = _resolve_gradle_bin(project_root)
    if not gradle_bin:
        return False, "Gradle wrapper (./gradlew) not found in project root.", []

    eng = engine.lower()
    if eng == "roborazzi":
        task = "recordRoborazziDebug" if mode == "record" else "verifyRoborazziDebug"
    elif eng == "paparazzi":
        task = "recordPaparazziDebug" if mode == "record" else "verifyPaparazziDebug"
    else:
        return False, f"Unsupported Gradle screenshot engine: {engine}", []

    cmd = [gradle_bin, task]
    if no_daemon:
        cmd.append("--no-daemon")
    for test_cls in _find_matching_snapshot_tests(project_root, screen_name):
        cmd.extend(["--tests", test_cls])
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=300,
        )
        out_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        snaps = _collect_snapshot_pngs(project_root, screen_name=screen_name)
        return proc.returncode == 0, out_text.strip(), snaps
    except Exception as exc:
        return False, str(exc), []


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

    ok, output, snaps = _run_gradle_screenshot_task(root, engine=chosen, mode="verify")
    return {
        "ok": ok,
        "engine": chosen,
        "message": "Visual regression verification passed." if ok else "Visual regression verification failed.",
        "output": output[-2000:],
        "snapshots": [str(s) for s in snaps],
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
        if eng == "roborazzi" and "roborazzi" not in toml_text:
            new_toml = _inject_toml_entries(
                new_toml,
                versions=['roborazzi = "1.43.1"', 'robolectric = "4.14.1"'],
                libraries=[
                    'roborazzi = { group = "io.github.takahirom.roborazzi", name = "roborazzi", version.ref = "roborazzi" }',
                    'roborazzi-compose = { group = "io.github.takahirom.roborazzi", name = "roborazzi-compose", version.ref = "roborazzi" }',
                    'roborazzi-junit-rule = { group = "io.github.takahirom.roborazzi", name = "roborazzi-junit-rule", version.ref = "roborazzi" }',
                    'robolectric = { group = "org.robolectric", name = "robolectric", version.ref = "robolectric" }',
                ],
                plugins=['roborazzi = { id = "io.github.takahirom.roborazzi", version.ref = "roborazzi" }'],
            )
        elif eng == "paparazzi" and "paparazzi" not in toml_text:
            new_toml = _inject_toml_entries(
                new_toml,
                versions=['paparazzi = "1.3.5"'],
                libraries=[],
                plugins=['paparazzi = { id = "app.cash.paparazzi", version.ref = "paparazzi" }'],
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
                "    testImplementation(platform(libs.androidx.compose.bom))",
                "    testImplementation(libs.androidx.compose.ui.test.junit4)",
            ]
            missing_deps = [d for d in dep_lines if d.strip() not in new_g]
            if missing_deps and "dependencies {" in new_g:
                new_g = new_g.replace("dependencies {\n", "dependencies {\n" + "\n".join(missing_deps) + "\n", 1)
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


def _starter_snapshot_test(namespace: str, engine: str) -> str:
    if engine == "roborazzi":
        return f"""package {namespace}

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ScreenSnapshotTest {{
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun captureSampleScreen() {{
        composeRule.setContent {{
            MaterialTheme {{
                Text("UniForge Roborazzi Ready")
            }}
        }}
        composeRule.onRoot().captureRoboImage("build/outputs/roborazzi/ScreenSnapshot.png")
    }}
}}
"""
    return f"""package {namespace}

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import app.cash.paparazzi.Paparazzi
import org.junit.Rule
import org.junit.Test

class PaparazziScreenSnapshotTest {{
    @get:Rule
    val paparazzi = Paparazzi()

    @Test
    fun captureSampleScreen() {{
        paparazzi.snapshot {{
            MaterialTheme {{
                Text("UniForge Paparazzi Ready")
            }}
        }}
    }}
}}
"""


def _try_exact_compose_preview(bp: ScreenBlueprint, out_path: Path) -> bool:
    """Attempt pixel-exact Compose rendering via `android preview render` when @Preview exists."""
    android_bin = shutil.which("android")
    if not android_bin or not bp.preview_functions:
        return False
    try:
        proc = subprocess.run(
            [android_bin, "preview", "render", bp.source_path, "-o", str(out_path)],
            cwd=bp.project_root,
            capture_output=True,
            text=True,
            timeout=90,
        )
        return proc.returncode == 0 and out_path.exists()
    except Exception:
        return False


def _build_studio_html(bp: ScreenBlueprint, initial_theme: str = "light", initial_device: str = "phone", watch: bool = False, standalone_frame: bool = False) -> str:
    bp_json = json.dumps(bp.to_dict())
    screen_title = html.escape(bp.screen_name)
    device_cls = f"device {initial_theme.lower()}" + (" tablet" if initial_device.lower() == "tablet" else "")
    reload_script = (
        """
        let lastMtime = null;
        setInterval(async () => {
          try {
            const r = await fetch('/__mtime');
            const d = await r.json();
            if (lastMtime !== null && d.mtime !== lastMtime) location.reload();
            lastMtime = d.mtime;
          } catch (_) {}
        }, 1200);
        """
        if watch
        else ""
    )
    inspector_display = "none" if standalone_frame else "flex"
    body_bg = "transparent" if standalone_frame else "#0b1117"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>UniForge Screen Studio — {screen_title}</title>
<style>
  :root {{ --primary: {bp.theme_tokens['primary']}; --secondary: {bp.theme_tokens['secondary']}; --purple: {bp.theme_tokens['purple']}; --warning: {bp.theme_tokens['warning']}; --critical: {bp.theme_tokens['critical']}; }}
  * {{ box-sizing: border-box; font-family: 'Inter', system-ui, -apple-system, sans-serif; }}
  body {{ margin: 0; background: {body_bg}; color: #e2e8f0; display: flex; min-height: 100vh; }}
  .stage {{ flex: 1; display: flex; align-items: center; justify-content: center; padding: {0 if standalone_frame else 24}px; }}
  .device {{ width: 390px; height: 844px; border-radius: 34px; border: 6px solid #1e293b; overflow: hidden; display: flex; flex-direction: column; box-shadow: 0 24px 60px rgba(0,0,0,0.45); }}
  .device.tablet {{ width: 960px; height: 600px; border-radius: 22px; flex-direction: row; }}
  .device.light {{ background: {bp.theme_tokens['bg_light']}; color: #0f172a; }}
  .device.dark {{ background: {bp.theme_tokens['bg_dark']}; color: #f8fafc; }}
  .status-bar {{ display: flex; justify-content: space-between; padding: 8px 18px 4px; font-size: 11px; font-weight: 600; opacity: 0.75; }}
  .nav-rail {{ display: none; width: 76px; padding: 16px 8px; border-right: 1px solid rgba(148,163,184,0.22); flex-direction: column; gap: 10px; }}
  .device.tablet .nav-rail {{ display: flex; }}
  .device.tablet .bottom-bar {{ display: none; }}
  .screen-wrap {{ flex: 1; display: flex; flex-direction: column; overflow: hidden; }}
  .scroll {{ flex: 1; overflow-y: auto; padding: 12px 16px; display: flex; flex-direction: column; gap: 12px; }}
  .topbar {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 6px 2px; }}
  .brand {{ display: flex; align-items: center; gap: 10px; }}
  .brand-badge {{ width: 36px; height: 36px; border-radius: 10px; background: var(--primary); color: #fff; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 20px; }}
  .pill {{ padding: 4px 10px; border-radius: 999px; font-size: 11px; font-weight: 600; background: rgba(22,163,74,0.14); color: #16a34a; border: 1px solid rgba(22,163,74,0.3); }}
  .card {{ padding: 14px; border-radius: 18px; border: 1px solid rgba(148,163,184,0.24); cursor: pointer; box-shadow: 0 4px 14px rgba(15,23,42,0.05); }}
  .light .card {{ background: #ffffff; }}
  .dark .card {{ background: {bp.theme_tokens['surface_dark']}; }}
  .hero {{ background: linear-gradient(135deg, rgba(0,137,123,0.14), rgba(0,137,123,0.04)); border: 1.5px solid var(--primary); }}
  .dark .hero {{ background: linear-gradient(135deg, rgba(0,137,123,0.28), rgba(0,137,123,0.08)); }}
  .search-input {{ width: 100%; padding: 12px 16px; border-radius: 26px; border: 1px solid rgba(148,163,184,0.32); background: rgba(255,255,255,0.9); color: #0f172a; font-size: 13px; box-shadow: 0 2px 10px rgba(15,23,42,0.04); }}
  .dark .search-input {{ background: {bp.theme_tokens['surface_dark']}; color: #f8fafc; }}
  .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }}
  .tablet .grid {{ grid-template-columns: repeat(4, 1fr); }}
  .tile-icon {{ width: 34px; height: 34px; border-radius: 10px; display: flex; align-items: center; justify-content: center; color: #fff; font-weight: 700; font-size: 13px; margin-bottom: 8px; }}
  .bottom-bar {{ display: flex; justify-content: space-around; padding: 8px 6px; border-top: 1px solid rgba(148,163,184,0.22); }}
  .tab-btn {{ min-width: 48px; min-height: 48px; border: none; background: transparent; color: inherit; cursor: pointer; font-size: 11px; border-radius: 14px; font-weight: 600; }}
  .tab-btn.active {{ color: var(--primary); background: rgba(0,137,123,0.12); }}
  .touch-debug .card, .touch-debug .tab-btn {{ outline: 2px dashed #22c55e; }}
  .inspector {{ width: 320px; background: #111827; border-left: 1px solid #1f2937; padding: 18px; display: {inspector_display}; flex-direction: column; gap: 14px; }}
  .btn {{ padding: 10px 12px; border-radius: 10px; border: 1px solid #334155; background: #1e293b; color: #f8fafc; cursor: pointer; font-weight: 600; }}
  .btn.primary {{ background: var(--primary); border-color: var(--primary); }}
  .sheet {{ display: none; padding: 16px; border-top: 2px solid var(--primary); background: rgba(15,23,42,0.96); color: #f8fafc; }}
  .sheet.open {{ display: block; }}
  .chip {{ display: inline-block; padding: 4px 10px; border-radius: 999px; font-size: 11px; background: rgba(0,137,123,0.16); color: var(--primary); margin: 2px; cursor: pointer; }}
</style>
</head>
<body>
  <div class="stage">
    <div id="device" class="{device_cls}">
      <div class="nav-rail" id="navRail"></div>
      <div class="screen-wrap">
        <div class="status-bar"><span>23:58</span><span>5G • 100%</span></div>
        <div class="scroll" id="screenBody"></div>
        <div id="sheetDrawer" class="sheet"></div>
        <div class="bottom-bar" id="bottomBar"></div>
      </div>
    </div>
  </div>
  <aside class="inspector">
    <h3 style="margin:0">UniForge Screen Studio</h3>
    <div style="font-size:12px;color:#94a3b8" id="metaInfo"></div>
    <button class="btn primary" onclick="toggleDevice()">Toggle Phone / Tablet</button>
    <button class="btn" onclick="toggleTheme()">Toggle Light / Dark</button>
    <button class="btn" onclick="toggleTouchBounds()">48dp Touch Bounds</button>
    <button class="btn" id="snapToggleBtn" style="display:none" onclick="toggleSnapshotMode()">Real PNG Snapshot</button>
    <select class="btn" id="snapSelect" style="display:none" onchange="selectSnapshotFrame(this.value)"></select>
    <div>
      <div style="font-size:12px;color:#94a3b8;margin-bottom:6px">Sheets & Modals:</div>
      <div id="sheetButtons"></div>
    </div>
    <div style="font-size:12px;color:#94a3b8" id="clickLog">Click any component to inspect...</div>
  </aside>
<script>
const BP = {bp_json};
let activeTab = 'Home';
let searchQ = '';
let showRealSnapshot = Array.isArray(BP.real_snapshots) && BP.real_snapshots.length > 0;
let activeSnapIdx = 0;
const tabs = ['Home', 'Sales', 'Inventory', 'Reports', 'More'];
const tileColors = [BP.theme_tokens.primary, BP.theme_tokens.purple, BP.theme_tokens.critical, BP.theme_tokens.secondary];

function render() {{
  document.getElementById('metaInfo').textContent = BP.screen_name + ' • ' + BP.nodes.length + ' components';
  const snapBtn = document.getElementById('snapToggleBtn');
  const snapSel = document.getElementById('snapSelect');
  if (BP.real_snapshots && BP.real_snapshots.length > 0) {{
    snapBtn.style.display = 'block';
    snapBtn.textContent = showRealSnapshot ? 'Interactive Wireframe' : 'Real PNG Snapshot (' + BP.real_snapshots.length + ')';
    snapSel.style.display = showRealSnapshot ? 'block' : 'none';
    snapSel.innerHTML = '';
    BP.real_snapshots.forEach((s, idx) => {{
      const opt = document.createElement('option');
      opt.value = idx;
      opt.textContent = s.name;
      if (idx === activeSnapIdx) opt.selected = true;
      snapSel.appendChild(opt);
    }});
  }}
  const rail = document.getElementById('navRail');
  const bar = document.getElementById('bottomBar');
  rail.innerHTML = ''; bar.innerHTML = '';
  tabs.forEach(t => {{
    const b1 = document.createElement('button');
    b1.className = 'tab-btn' + (t === activeTab ? ' active' : '');
    b1.textContent = t;
    b1.onclick = () => {{ activeTab = t; logClick('NavTab -> ' + t); render(); }};
    rail.appendChild(b1);
    const b2 = b1.cloneNode(true);
    b2.onclick = b1.onclick;
    bar.appendChild(b2);
  }});

  const body = document.getElementById('screenBody');
  body.innerHTML = '';
  if (showRealSnapshot && BP.real_snapshots && BP.real_snapshots.length > 0) {{
    const s = BP.real_snapshots[activeSnapIdx] || BP.real_snapshots[0];
    const wrap = document.createElement('div');
    wrap.className = 'card';
    wrap.innerHTML = '<div style="font-size:12px;font-weight:700;margin-bottom:8px">' + s.name + ' (Real Compose PNG)</div><img src="' + s.data_uri + '" style="width:100%;border-radius:12px;display:block"/>';
    body.appendChild(wrap);
    return;
  }}
  BP.nodes.forEach((n, idx) => {{
    if (searchQ && !JSON.stringify(n).toLowerCase().includes(searchQ.toLowerCase())) return;
    if (n.kind === 'topbar') {{
      const tb = document.createElement('div');
      tb.className = 'topbar';
      tb.innerHTML = '<div class="brand"><div class="brand-badge">+</div><div><div style="font-weight:800;font-size:16px">' + (n.labels[0] || BP.screen_name) + '</div><div style="font-size:11px;opacity:0.7">' + (n.labels[1] || 'Compose Screen') + '</div></div></div><span class="pill">Offline Ready</span>';
      body.appendChild(tb);
    }} else if (n.kind === 'search') {{
      const inp = document.createElement('input');
      inp.className = 'search-input';
      inp.placeholder = n.labels[0] || 'Search medicine, customer, invoice...';
      inp.value = searchQ;
      inp.oninput = (e) => {{ searchQ = e.target.value; render(); }};
      body.appendChild(inp);
    }} else if (n.kind === 'action_grid') {{
      const g = document.createElement('div');
      g.className = 'grid';
      const items = (n.labels.length ? n.labels : n.actions).slice(0, 4);
      (items.length ? items : [n.name]).forEach((lbl, i) => {{
        const c = document.createElement('div');
        c.className = 'card';
        c.innerHTML = '<div class="tile-icon" style="background:' + tileColors[i % tileColors.length] + '">' + (i + 1) + '</div><div style="font-weight:700;font-size:13px">' + lbl + '</div>';
        c.onclick = () => logClick('Action: ' + lbl);
        g.appendChild(c);
      }});
      body.appendChild(g);
    }} else {{
      const c = document.createElement('div');
      c.className = 'card' + (n.kind === 'hero_cta' ? ' hero' : '');
      const titleText = n.labels[0] || n.name;
      const subText = n.labels.slice(1, 3).join(' • ') || n.source_file;
      c.innerHTML = '<div style="font-weight:800;font-size:14px">' + titleText + '</div><div style="font-size:12px;opacity:0.75;margin-top:4px">' + subText + '</div>';
      c.onclick = () => logClick('Clicked ' + n.name + ' (' + n.source_file + ')');
      body.appendChild(c);
    }}
  }});

  const sb = document.getElementById('sheetButtons');
  sb.innerHTML = '';
  BP.sheets.forEach(s => {{
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = s;
    chip.onclick = () => openSheet(s);
    sb.appendChild(chip);
  }});
}}
function openSheet(name) {{
  const d = document.getElementById('sheetDrawer');
  d.className = 'sheet open';
  d.innerHTML = '<strong>' + name + '</strong><p style="font-size:12px;margin:6px 0">Interactive modal preview</p><button class="btn" onclick="closeSheet()">Close</button>';
  logClick('Opened sheet: ' + name);
}}
function closeSheet() {{ document.getElementById('sheetDrawer').className = 'sheet'; }}
function toggleDevice() {{ document.getElementById('device').classList.toggle('tablet'); }}
function toggleTheme() {{
  const el = document.getElementById('device');
  el.classList.toggle('light'); el.classList.toggle('dark');
}}
function toggleSnapshotMode() {{ showRealSnapshot = !showRealSnapshot; render(); }}
function selectSnapshotFrame(idx) {{ activeSnapIdx = parseInt(idx, 10) || 0; render(); }}
function toggleTouchBounds() {{ document.getElementById('device').classList.toggle('touch-debug'); }}
function logClick(msg) {{ document.getElementById('clickLog').textContent = 'Last Event: ' + msg; }}
render();
{reload_script}
</script>
</body>
</html>"""


def _render_via_playwright(html_content: str, out_path: Path, is_tablet: bool) -> bool:
    """Use Playwright + Chromium/Chrome to capture crisp high-DPI pixel screenshot of #device."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return False

    tmp_html = Path(tempfile.gettempdir()) / f"uniforge_studio_{os.getpid()}.html"
    tmp_html.write_text(html_content, encoding="utf-8")
    try:
        with sync_playwright() as p:
            exe = shutil.which("google-chrome") or shutil.which("chromium")
            browser = p.chromium.launch(executable_path=exe, headless=True) if exe else p.chromium.launch(headless=True)
            vw, vh = (1080, 720) if is_tablet else (480, 920)
            page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=2)
            page.goto(f"file://{tmp_html}")
            page.wait_for_selector("#device")
            loc = page.locator("#device")
            if out_path.suffix.lower() in {".jpg", ".jpeg"}:
                loc.screenshot(path=str(out_path), type="jpeg", quality=92)
            else:
                loc.screenshot(path=str(out_path), type="png")
            browser.close()
        return out_path.exists()
    except Exception:
        return False
    finally:
        tmp_html.unlink(missing_ok=True)


def _export_snapshot_to_out(snap_path: Path, out_path: Path) -> Path:
    if out_path.suffix.lower() in {".jpg", ".jpeg"}:
        with Image.open(snap_path) as im:
            im.convert("RGB").save(out_path, format="JPEG", quality=92)
    else:
        shutil.copy2(snap_path, out_path)
    return out_path


def render_screen_bundle(
    screen_path: Path,
    out_path: Path,
    theme: str = "light",
    device: str = "phone",
    exact: bool = False,
    engine: str = "auto",
    no_daemon: bool = False,
    write_audit: bool = True,
) -> Dict[str, Any]:
    """Render Screen.kt and return structured image + audit bundle for CLI/AI agents."""
    bp = extract_screen_blueprint(screen_path)
    out = Path(out_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    project_root = Path(bp.project_root)

    eng = engine.lower()
    if eng == "auto":
        info = detect_screenshot_engines(project_root)
        if info["recommended"] in {"roborazzi", "paparazzi"}:
            eng = info["recommended"]

    used_engine = "ast"
    if eng in {"roborazzi", "paparazzi"}:
        ok, msg, snaps = _run_gradle_screenshot_task(
            project_root, engine=eng, mode="record", screen_name=bp.screen_name, no_daemon=no_daemon
        )
        if ok and snaps:
            _export_snapshot_to_out(snaps[0], out)
            used_engine = eng
        else:
            console.print(f"[yellow]⚠ {eng.title()} capture unavailable ({msg[:120]}); falling back to Studio render.[/yellow]")

    if used_engine == "ast":
        if exact and _try_exact_compose_preview(bp, out):
            used_engine = "android-preview"
        else:
            html_doc = _build_studio_html(bp, initial_theme=theme, initial_device=device, watch=False, standalone_frame=True)
            if _render_via_playwright(html_doc, out, is_tablet=(device.lower() == "tablet")):
                used_engine = "playwright"
            else:
                is_dark = theme.lower() == "dark"
                is_tablet = device.lower() == "tablet"
                width, height = (1280, 800) if is_tablet else (540, 1140)
                bg = (7, 11, 14) if is_dark else (248, 250, 252)
                surface = (15, 23, 30) if is_dark else (255, 255, 255)
                img = Image.new("RGB", (width, height), bg)
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle([20, 20, width - 20, 90], radius=16, fill=surface)
                draw.text((36, 44), bp.screen_name, fill=(0, 137, 123), font=ImageFont.load_default())
                fmt = "JPEG" if out.suffix.lower() in {".jpg", ".jpeg"} else "PNG"
                img.save(out, format=fmt)
                used_engine = "pillow"

    audit = build_screen_audit(bp, out)
    audit["engine"] = used_engine
    audit["output_path"] = str(out)
    if write_audit:
        audit_path = out.with_suffix(".audit.json")
        audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
        audit["audit_path"] = str(audit_path)
    return audit


def render_screen_image(
    screen_path: Path,
    out_path: Path,
    theme: str = "light",
    device: str = "phone",
    exact: bool = False,
    engine: str = "auto",
) -> Path:
    """Render Screen.kt using Roborazzi/Paparazzi, @Preview (--exact), Playwright Chromium, or Pillow."""
    res = render_screen_bundle(
        screen_path=screen_path,
        out_path=out_path,
        theme=theme,
        device=device,
        exact=exact,
        engine=engine,
        write_audit=False,
    )
    return Path(res["output_path"])


def render_interactive_preview(screen_path: Path, out_html: Path, watch: bool = False) -> Path:
    """Generate a self-contained HTML5 interactive Phone/Tablet simulator with Inspector controls."""
    bp = extract_screen_blueprint(screen_path)
    doc = _build_studio_html(bp, initial_theme="light", initial_device="phone", watch=watch, standalone_frame=False)
    out = Path(out_html).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out


def serve_interactive_preview(screen_path: Path, out_html: Path, port: int = 8765) -> None:
    """Serve the interactive HTML5 preview with hot-reload on .kt changes."""
    sp = Path(screen_path).resolve()
    render_interactive_preview(sp, out_html, watch=True)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(out_html.parent), **kwargs)

        def do_GET(self):
            if self.path == "/__mtime":
                mtime = os.path.getmtime(sp) if sp.exists() else 0.0
                render_interactive_preview(sp, out_html, watch=True)
                payload = json.dumps({"mtime": mtime}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)
                return
            if self.path == "/":
                self.path = "/" + out_html.name
            return super().do_GET()

        def log_message(self, format, *args):
            return

    with socketserver.TCPServer(("127.0.0.1", port), Handler) as httpd:
        console.print(f"[bold green]UniForge Screen Studio Live:[/bold green] http://127.0.0.1:{port}/")
        httpd.serve_forever()
