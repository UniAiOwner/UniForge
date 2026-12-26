"""UniForge Screen Studio: host-side Compose snapshots and synthetic wireframes."""

import http.server
import json
import os
import shutil
import socketserver
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import Image, ImageDraw, ImageFont
from rich.console import Console

from .screen_blueprint import (
    ScreenBlueprint,
    ScreenComponentNode,
    _build_component_index,
    _classify_node_kind,
    _collect_snapshot_pngs,
    _extract_strings,
    _extract_ui_state_defaults,
    _find_project_root,
    extract_screen_blueprint,
    extract_theme_tokens,
)
from .screen_snapshot_engines import (
    _find_capture_snapshot_tests,
    _find_matching_snapshot_tests,
    _inject_toml_entries,
    _resolve_gradle_bin,
    _run_gradle_screenshot_task,
    _starter_snapshot_test,
    build_screen_audit,
    detect_screenshot_engines,
    diff_screen_images,
    setup_screenshot_engine,
    verify_screen_snapshots,
)

__all__ = [
    "ScreenBlueprint",
    "ScreenComponentNode",
    "_build_component_index",
    "_build_studio_html",
    "_classify_node_kind",
    "_collect_snapshot_pngs",
    "_export_snapshot_to_out",
    "_extract_strings",
    "_extract_ui_state_defaults",
    "_find_matching_snapshot_tests",
    "_find_project_root",
    "_inject_toml_entries",
    "_render_via_playwright",
    "_resolve_gradle_bin",
    "_run_gradle_screenshot_task",
    "_starter_snapshot_test",
    "_try_exact_compose_preview",
    "build_screen_audit",
    "detect_screenshot_engines",
    "diff_screen_images",
    "extract_screen_blueprint",
    "extract_theme_tokens",
    "render_interactive_preview",
    "render_screen_bundle",
    "render_screen_image",
    "serve_interactive_preview",
    "setup_screenshot_engine",
    "verify_screen_snapshots",
]

console = Console()

# Reference viewports are logical Android app-window sizes, not claims about
# particular OEM phones. Insets and density are inputs to host render adapters.
SCREEN_STUDIO_PROFILES: Dict[str, Dict[str, Any]] = {
    "compact": {
        "width_dp": 360,
        "height_dp": 800,
        "density_dpi": 420,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
    "standard": {
        "width_dp": 393,
        "height_dp": 873,
        "density_dpi": 420,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
    "large": {
        "width_dp": 432,
        "height_dp": 960,
        "density_dpi": 480,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
    "landscape": {
        "width_dp": 800,
        "height_dp": 360,
        "density_dpi": 420,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 0, "left": 24, "right": 24},
    },
    # Explicit width-boundary fixtures for adaptive layout verification.
    "breakpoint-599": {
        "width_dp": 599,
        "height_dp": 800,
        "density_dpi": 420,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
    "breakpoint-600": {
        "width_dp": 600,
        "height_dp": 800,
        "density_dpi": 420,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
    "breakpoint-839": {
        "width_dp": 839,
        "height_dp": 800,
        "density_dpi": 420,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
    "breakpoint-840": {
        "width_dp": 840,
        "height_dp": 800,
        "density_dpi": 420,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
    # Compatibility profile for callers that still use `device="tablet"`.
    "tablet": {
        "width_dp": 960,
        "height_dp": 600,
        "density_dpi": 240,
        "font_scale": 1.0,
        "insets_dp": {"top": 24, "bottom": 24, "left": 0, "right": 0},
    },
}
WINDOW_WIDTH_BREAKPOINTS_DP = (599, 600, 839, 840)


def get_screen_studio_profile(profile: Optional[str] = None, device: str = "phone") -> Dict[str, Any]:
    """Return an explicit logical viewport profile and Android window classes."""
    name = (profile or ("tablet" if device.lower() == "tablet" else "standard")).lower()
    if name not in SCREEN_STUDIO_PROFILES:
        raise ValueError(f"Unknown Screen Studio profile {name!r}; choose one of {', '.join(SCREEN_STUDIO_PROFILES)}.")
    selected = dict(SCREEN_STUDIO_PROFILES[name])
    width = int(selected["width_dp"])
    height = int(selected["height_dp"])
    insets = selected["insets_dp"]
    density_scale = float(selected["density_dpi"]) / 160.0
    selected.update(
        {
            "name": name,
            "density": density_scale,
            "density_scale": density_scale,
            "estimated_pixel_size": {
                "width_px": round(width * density_scale),
                "height_px": round(height * density_scale),
                "estimate_only": True,
            },
            "safe_content_size_dp": {
                "width": width - int(insets["left"]) - int(insets["right"]),
                "height": height - int(insets["top"]) - int(insets["bottom"]),
            },
            "status_bar_inset_dp": int(insets["top"]),
            "navigation_bar_inset_dp": int(insets["bottom"]),
            "side_gesture_insets_dp": {"left": int(insets["left"]), "right": int(insets["right"])},
            "width_class": "compact" if width < 600 else "medium" if width < 840 else "expanded" if width < 1200 else "large" if width < 1600 else "extra-large",
            "height_class": "compact" if height < 480 else "medium" if height < 900 else "expanded",
            "breakpoint_probe_widths_dp": list(WINDOW_WIDTH_BREAKPOINTS_DP),
            "breakpoint_probe_classes": {
                "599": "compact",
                "600": "medium",
                "839": "medium",
                "840": "expanded",
            },
            "profile_kind": "reference viewport; not a physical OEM device model",
        }
    )
    return selected


def _try_exact_compose_preview(bp: ScreenBlueprint, out_path: Path) -> bool:
    """Return false: the Android CLI has no supported `preview render` command.

    Kept for API compatibility with older callers. Native previews must use a
    configured host-side Compose snapshot test instead of claiming this path
    produced a real Compose render.
    """
    return False


def _validate_output_path(
    screen_path: Path, out_path: Path, allowed_suffixes: set[str]
) -> tuple[Path, Path]:
    """Resolve paths and reject output aliases that could destroy source code."""
    source = Path(screen_path).resolve(strict=True)
    output = Path(out_path).resolve()
    if source == output:
        raise ValueError(f"Output path must not overwrite the Compose source file: {source}")
    if output.suffix.lower() not in allowed_suffixes:
        raise ValueError(f"Output must use one of: {', '.join(sorted(allowed_suffixes))}")
    return source, output


def _build_studio_html(
    bp: ScreenBlueprint,
    initial_theme: str = "light",
    initial_device: str = "phone",
    watch: bool = False,
    standalone_frame: bool = False,
    profile: Optional[Dict[str, Any]] = None,
) -> str:
    # Escaping '<' keeps source-derived text from terminating the inline script.
    bp_json = (
        json.dumps(bp.to_dict(), ensure_ascii=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    screen_title = (
        bp.screen_name.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )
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
    profile = profile or get_screen_studio_profile(device=initial_device)
    device_width_dp = int(profile["width_dp"])
    device_height_dp = int(profile["height_dp"])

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
  .device {{ width: {device_width_dp}px; height: {device_height_dp}px; border-radius: 34px; border: 6px solid #1e293b; overflow: hidden; display: flex; flex-direction: column; box-shadow: 0 24px 60px rgba(0,0,0,0.45); }}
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
    snapBtn.textContent = showRealSnapshot ? 'Synthetic Wireframe' : 'Discovered PNG (unverified, ' + BP.real_snapshots.length + ')';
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
    const caption = document.createElement('div');
    caption.style.cssText = 'font-size:12px;font-weight:700;margin-bottom:8px';
    caption.textContent = s.name + ' (discovered PNG; not verified by this render)';
    const image = document.createElement('img');
    image.src = s.data_uri;
    image.style.cssText = 'width:100%;border-radius:12px;display:block';
    wrap.append(caption, image);
    body.appendChild(wrap);
    return;
  }}
  BP.nodes.forEach((n, idx) => {{
    if (searchQ && !JSON.stringify(n).toLowerCase().includes(searchQ.toLowerCase())) return;
    if (n.kind === 'topbar') {{
      const tb = document.createElement('div');
      tb.className = 'topbar';
      const brand = document.createElement('div'); brand.className = 'brand';
      const badge = document.createElement('div'); badge.className = 'brand-badge'; badge.textContent = '+';
      const text = document.createElement('div');
      const title = document.createElement('div'); title.style.cssText = 'font-weight:800;font-size:16px'; title.textContent = n.labels[0] || BP.screen_name;
      const subtitle = document.createElement('div'); subtitle.style.cssText = 'font-size:11px;opacity:0.7'; subtitle.textContent = n.labels[1] || 'Compose Screen';
      text.append(title, subtitle); brand.append(badge, text); tb.append(brand);
      const pill = document.createElement('span'); pill.className = 'pill'; pill.textContent = 'Synthetic wireframe'; tb.append(pill);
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
        const icon = document.createElement('div'); icon.className = 'tile-icon'; icon.style.background = tileColors[i % tileColors.length]; icon.textContent = String(i + 1);
        const label = document.createElement('div'); label.style.cssText = 'font-weight:700;font-size:13px'; label.textContent = lbl;
        c.append(icon, label);
        c.onclick = () => logClick('Action: ' + lbl);
        g.appendChild(c);
      }});
      body.appendChild(g);
    }} else {{
      const c = document.createElement('div');
      c.className = 'card' + (n.kind === 'hero_cta' ? ' hero' : '');
      const titleText = n.labels[0] || n.name;
      const subText = n.labels.slice(1, 3).join(' • ') || n.source_file;
      const title = document.createElement('div'); title.style.cssText = 'font-weight:800;font-size:14px'; title.textContent = titleText;
      const subtitle = document.createElement('div'); subtitle.style.cssText = 'font-size:12px;opacity:0.75;margin-top:4px'; subtitle.textContent = subText;
      c.append(title, subtitle);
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
  d.replaceChildren();
  const title = document.createElement('strong'); title.textContent = name;
  const description = document.createElement('p'); description.style.cssText = 'font-size:12px;margin:6px 0'; description.textContent = 'Synthetic modal preview';
  const close = document.createElement('button'); close.className = 'btn'; close.textContent = 'Close'; close.onclick = closeSheet;
  d.append(title, description, close);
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


def _render_via_playwright(html_content: str, out_path: Path, profile: Dict[str, Any]) -> bool:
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
            density = float(profile["density_dpi"]) / 160.0
            vw = max(480, int(profile["width_dp"]))
            vh = max(920, int(profile["height_dp"]))
            page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=density)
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
    profile: Optional[str] = None,
) -> Dict[str, Any]:
    """Render a verified host-side Compose snapshot or an explicitly synthetic preview.

    ``auto`` and native engine names never fall back to a wireframe. Use
    ``engine='ast'`` to request the source-derived synthetic preview.
    """
    source, out = _validate_output_path(screen_path, out_path, {".png", ".jpg", ".jpeg"})
    if exact:
        raise RuntimeError(
            "The installed Android CLI does not provide the `preview render` command. "
            "Use a configured host-side Compose snapshot engine; `--exact` is unavailable."
        )
    bp = extract_screen_blueprint(source)
    profile_data = get_screen_studio_profile(profile, device)
    capture_metadata: Dict[str, Any] = {}
    out.parent.mkdir(parents=True, exist_ok=True)
    project_root = Path(bp.project_root)
    detection = detect_screenshot_engines(project_root)
    toolchain = detection.get("toolchain", {"status": "unknown", "components": {}})

    eng = engine.lower()
    if eng == "auto":
        if detection["recommended"] in {"roborazzi", "paparazzi"}:
            eng = detection["recommended"]
        else:
            raise RuntimeError(
                "No host-side Compose snapshot engine is configured. Run `uniforge screen-setup` "
                "and bind a snapshot test to this screen, or explicitly use `--engine ast` for a synthetic wireframe."
            )

    if eng in {"roborazzi", "paparazzi"}:
        if eng == "paparazzi":
            raise RuntimeError(
                "Paparazzi is supported for snapshot regression verification, but Screen Studio native capture "
                "currently requires Roborazzi's explicit fresh-output contract."
            )
        capture_tests = _find_capture_snapshot_tests(project_root, bp.screen_name)
        if not capture_tests:
            raise RuntimeError(
                f"No capture-enabled Compose snapshot test is mapped to {bp.screen_name}. Add a test that "
                "composes this screen and writes the PNG path from UNIFORGE_SCREEN_STUDIO_OUTPUT."
            )

        capture_result = _run_gradle_screenshot_task(
            project_root,
            engine=eng,
            mode="capture",
            screen_name=bp.screen_name,
            no_daemon=no_daemon,
            profile=profile_data,
            theme=theme,
        )
        if len(capture_result) == 4:
            ok, msg, snaps, capture_metadata = capture_result
        else:
            ok, msg, snaps = capture_result
            capture_metadata = {}
        candidates = [Path(p).resolve() for p in snaps if Path(p).exists()]
        if not candidates:
            state = "passed" if ok else "failed"
            raise RuntimeError(
                f"{eng.title()} native capture {state}, but it produced no fresh screenshot for "
                f"{bp.screen_name}. {msg[-1200:]}"
            )
        if len(candidates) != 1:
            raise RuntimeError(
                f"Snapshot test for {bp.screen_name} produced {len(candidates)} candidate images; "
                "cannot safely choose one. Rename/map the test output to the screen."
            )
        _export_snapshot_to_out(candidates[0], out)
        used_engine = eng
        baseline_match = None
        render_kind = "native-compose"
        render_message = "Fresh host-side Compose screenshot captured from the requested screen."
        profile_application = "adapter-declared" if capture_metadata.get("adapter_claims_profile_applied") is True else (
            "adapter-declared-not-applied" if capture_metadata.get("adapter_claims_profile_applied") is False else "unknown"
        )
        theme_application = "adapter-declared" if capture_metadata.get("adapter_claims_theme_applied") is True else (
            "adapter-declared-not-applied" if capture_metadata.get("adapter_claims_theme_applied") is False else "unknown"
        )
    elif eng in {"ast", "wireframe", "synthetic"}:
        html_doc = _build_studio_html(
            bp,
            initial_theme=theme,
            initial_device=device,
            watch=False,
            standalone_frame=True,
            profile=profile_data,
        )
        if _render_via_playwright(html_doc, out, profile=profile_data):
            used_engine = "synthetic-playwright"
        else:
            is_dark = theme.lower() == "dark"
            density = float(profile_data["density_dpi"]) / 160.0
            width = int(profile_data["width_dp"] * density)
            height = int(profile_data["height_dp"] * density)
            bg = (7, 11, 14) if is_dark else (248, 250, 252)
            surface = (15, 23, 30) if is_dark else (255, 255, 255)
            img = Image.new("RGB", (width, height), bg)
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle([20, 20, width - 20, 90], radius=16, fill=surface)
            draw.text((36, 44), bp.screen_name, fill=(0, 137, 123), font=ImageFont.load_default())
            fmt = "JPEG" if out.suffix.lower() in {".jpg", ".jpeg"} else "PNG"
            img.save(out, format=fmt)
            used_engine = "synthetic-pillow"
        baseline_match = None
        render_kind = "synthetic-wireframe"
        render_message = "Synthetic source-derived wireframe; not a Compose runtime render."
        profile_application = "synthetic-viewport-applied"
        theme_application = "synthetic-theme-applied"
    elif eng in {"android-preview", "preview"}:
        raise RuntimeError(
            "The installed Android CLI does not provide the `preview render` command. "
            "Use a configured host-side Compose snapshot engine; `--exact` cannot render this screen."
        )
    else:
        raise ValueError(f"Unsupported Screen Studio engine: {engine}")

    audit = build_screen_audit(bp, out)
    try:
        from PIL import ImageStat

        with Image.open(out) as rendered_img:
            gray = rendered_img.convert("L")
            stat = ImageStat.Stat(gray)
            stddev = round(float(stat.stddev[0]), 2)
            extrema = gray.getextrema()
            dyn_range = int(extrema[1] - extrema[0])
            non_blank = stddev > 2.0 and dyn_range > 10
            q_score = round(min(100.0, (dyn_range / 255.0) * 60.0 + min(stddev, 64.0) / 64.0 * 40.0), 1)
            audit["visual_quality"] = {
                "width_px": rendered_img.width,
                "height_px": rendered_img.height,
                "non_blank": non_blank,
                "luma_stddev": stddev,
                "dynamic_range": dyn_range,
                "visual_score": q_score,
            }
    except Exception:
        audit["visual_quality"] = {"non_blank": None, "visual_score": None}
    audit["engine"] = used_engine
    audit["render_kind"] = render_kind
    audit["render_message"] = render_message
    audit["theme"] = theme
    audit["baseline_match"] = baseline_match
    audit["output_path"] = str(out)
    audit["profile"] = {
        "requested": profile_data,
        "theme_requested": theme,
        "application_status": profile_application,
        "theme_status": theme_application,
        "insets_status": (
            "synthetic render does not model Android window insets"
            if render_kind == "synthetic-wireframe"
            else ("adapter-declared" if capture_metadata.get("insets_verified") is True else "requested-only; adapter inset handling unverified")
        ),
    }
    audit["toolchain"] = toolchain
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
    profile: Optional[str] = None,
) -> Path:
    """Render a host-side snapshot or explicitly synthetic wireframe."""
    res = render_screen_bundle(
        screen_path=screen_path,
        out_path=out_path,
        theme=theme,
        device=device,
        exact=exact,
        engine=engine,
        write_audit=False,
        profile=profile,
    )
    return Path(res["output_path"])


def render_interactive_preview(screen_path: Path, out_html: Path, watch: bool = False) -> Path:
    """Generate an explicitly synthetic HTML wireframe; this does not run Compose."""
    source, out = _validate_output_path(screen_path, out_html, {".html"})
    bp = extract_screen_blueprint(source)
    doc = _build_studio_html(bp, initial_theme="light", initial_device="phone", watch=watch, standalone_frame=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out


def serve_interactive_preview(screen_path: Path, out_html: Path, port: int = 8765) -> None:
    """Serve only the generated synthetic HTML and rebuild it only after source changes."""
    sp = Path(screen_path).resolve()
    out = Path(_validate_output_path(sp, out_html, {".html"})[1])
    render_interactive_preview(sp, out, watch=True)
    last_mtime = sp.stat().st_mtime_ns

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            nonlocal last_mtime
            if self.path == "/__mtime":
                mtime = sp.stat().st_mtime_ns if sp.exists() else 0
                if mtime != last_mtime and sp.exists():
                    render_interactive_preview(sp, out, watch=True)
                    last_mtime = mtime
                payload = json.dumps({"mtime": mtime}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)
                return
            if self.path not in {"/", f"/{out.name}"}:
                self.send_error(404)
                return
            try:
                data = out.read_bytes()
            except OSError:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format, *args):
            return

    with socketserver.TCPServer(("127.0.0.1", port), Handler) as httpd:
        console.print(f"[bold green]Synthetic Screen Studio Wireframe:[/bold green] http://127.0.0.1:{port}/")
        httpd.serve_forever()
