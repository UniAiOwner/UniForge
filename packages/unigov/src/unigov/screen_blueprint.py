"""Screen Blueprint & Compose/UiState AST Extraction for UniGov Screen Studio."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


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

    stem_match = re.search(
        rf"@Composable(?:\s+@\w+(?:\([^)]*\))?)*\s*(?:public\s+|internal\s+|private\s+)?fun\s+({re.escape(sp.stem)})\b",
        text,
    )
    comp_match = stem_match or re.search(
        r"^@Composable(?:\s+@\w+(?:\([^)]*\))?)*\s*(?:public\s+)?fun\s+(\w+)",
        text,
        re.MULTILINE,
    ) or re.search(r"@Composable\s*(?:private\s+|internal\s+)?fun\s+(\w+)", text)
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


