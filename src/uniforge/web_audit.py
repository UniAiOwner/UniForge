"""Plan #5: Next.js / Web Static, SSR HTML, and Multi-Viewport Headless Browser Auditor."""

from __future__ import annotations

import importlib
import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import build_opener

_NEXT_ERROR_MARKERS = (
    "Application error: a client-side exception has occurred",
    "__next_error__",
    "NEXT_NOT_FOUND",
)


class _HtmlAuditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.has_lang = False
        self.has_viewport = False
        self.imgs_missing_alt = 0
        self.empty_buttons = 0
        self._in_button = False
        self._button_has_label = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "html" and attr_map.get("lang", "").strip():
            self.has_lang = True
        if t == "meta" and attr_map.get("name", "").lower() == "viewport" and attr_map.get("content", "").strip():
            self.has_viewport = True
        if t == "img" and "alt" not in attr_map:
            self.imgs_missing_alt += 1
        if t == "button":
            self._in_button = True
            self._button_has_label = bool(attr_map.get("aria-label", "").strip() or attr_map.get("title", "").strip())

    def handle_data(self, data: str) -> None:
        if self._in_button and data.strip():
            self._button_has_label = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "button" and self._in_button:
            if not self._button_has_label:
                self.empty_buttons += 1
            self._in_button = False


def discover_nextjs_routes(web_dir: Path) -> List[str]:
    """Discover static App Router page routes from `src/app` or `app`."""
    routes: List[str] = []
    for base_name in ("src/app", "app"):
        app_dir = web_dir / base_name
        if not app_dir.is_dir():
            continue
        for page_file in sorted(app_dir.rglob("page.*")):
            if page_file.suffix not in {".tsx", ".ts", ".jsx", ".js"}:
                continue
            rel = page_file.parent.relative_to(app_dir)
            parts = [p for p in rel.parts if not (p.startswith("(") and p.endswith(")"))]
            if any("[" in p for p in parts):
                continue
            route = "/" + "/".join(parts) if parts else "/"
            if route not in routes:
                routes.append(route)
    return routes or ["/"]


def audit_html_document(html: str, *, route: str = "/") -> Dict[str, Any]:
    """Audit SSR HTML for Next.js error overlays and baseline accessibility metadata."""
    findings: List[Dict[str, str]] = []
    for marker in _NEXT_ERROR_MARKERS:
        if marker in html:
            findings.append({
                "code": "NEXT_RUNTIME_ERROR_OVERLAY",
                "severity": "HIGH",
                "route": route,
                "detail": f"Detected Next.js error marker '{marker}'.",
            })

    parser = _HtmlAuditParser()
    parser.feed(html)
    if not parser.has_lang:
        findings.append({"code": "MISSING_HTML_LANG", "severity": "LOW", "route": route, "detail": "<html lang> missing."})
    if not parser.has_viewport:
        findings.append({"code": "MISSING_VIEWPORT_META", "severity": "MEDIUM", "route": route, "detail": "<meta name='viewport'> missing."})
    if parser.imgs_missing_alt > 0:
        findings.append({"code": "IMG_MISSING_ALT", "severity": "MEDIUM", "route": route, "detail": f"{parser.imgs_missing_alt} <img> tag(s) missing alt."})
    if parser.empty_buttons > 0:
        findings.append({"code": "BUTTON_MISSING_LABEL", "severity": "MEDIUM", "route": route, "detail": f"{parser.empty_buttons} <button> tag(s) have no text or aria-label."})

    blocking = sum(1 for f in findings if f["severity"] in {"HIGH", "MEDIUM"})
    return {"passed": blocking == 0, "blocking_findings": blocking, "findings": findings}


def _run_static_web_checks(web_dir: Path) -> Dict[str, Any]:
    results: Dict[str, Any] = {"tsc_passed": None, "lint_passed": None, "errors": []}
    pkg_json = web_dir / "package.json"
    if not pkg_json.is_file():
        results["errors"].append(f"Missing package.json in {web_dir}")
        return results

    npx_bin = shutil.which("npx")
    npm_bin = shutil.which("npm")
    if (web_dir / "tsconfig.json").is_file() and npx_bin:
        proc = subprocess.run([npx_bin, "tsc", "--noEmit"], cwd=web_dir, capture_output=True, text=True, timeout=60, check=False)
        results["tsc_passed"] = proc.returncode == 0
        if proc.returncode != 0:
            results["errors"].append(f"tsc failed: {(proc.stdout + proc.stderr).strip()[:400]}")

    try:
        scripts = json.loads(pkg_json.read_text(encoding="utf-8")).get("scripts", {})
    except (OSError, json.JSONDecodeError):
        scripts = {}
    if "lint" in scripts and npm_bin:
        proc = subprocess.run([npm_bin, "run", "lint"], cwd=web_dir, capture_output=True, text=True, timeout=60, check=False)
        results["lint_passed"] = proc.returncode == 0
        if proc.returncode != 0:
            results["errors"].append(f"npm run lint failed: {(proc.stdout + proc.stderr).strip()[:400]}")
    return results


def _run_playwright_viewport_audit(
    base_url: str,
    routes: List[str],
    out_dir: Path,
) -> Dict[str, Any]:
    """Run real headless Chromium checks across Mobile (390x844) and Desktop (1440x900) if Playwright is installed."""
    try:
        sync_playwright = importlib.import_module("playwright.sync_api").sync_playwright
    except ImportError:
        return {"browser_audit_executed": False, "reason": "playwright Python package not installed"}

    out_dir.mkdir(parents=True, exist_ok=True)
    findings: List[Dict[str, Any]] = []
    screenshots: List[str] = []
    viewports = [("mobile", 390, 844), ("desktop", 1440, 900)]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            for vp_name, width, height in viewports:
                page = browser.new_page(viewport={"width": width, "height": height})
                console_errors: List[str] = []
                page_errors: List[str] = []
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                for route in routes:
                    target_url = base_url.rstrip("/") + route
                    resp = page.goto(target_url, wait_until="networkidle", timeout=20000)
                    status = resp.status if resp else 0
                    if status >= 400 or status == 0:
                        findings.append({"code": "HTTP_ERROR", "severity": "HIGH", "route": route, "viewport": vp_name, "detail": f"HTTP {status}"})

                    dom_metrics = page.evaluate(
                        """() => {
                            const overflow = document.documentElement.scrollWidth > window.innerWidth;
                            const small = [];
                            for (const el of document.querySelectorAll('button, a, input, select')) {
                                const r = el.getBoundingClientRect();
                                if (r.width === 0 && r.height === 0) continue;
                                if (r.width < 44 || r.height < 44) {
                                    small.push((el.textContent || el.getAttribute('aria-label') || el.tagName).trim().slice(0, 40));
                                }
                            }
                            return { overflow, smallCount: small.length, smallSample: small.slice(0, 5) };
                        }"""
                    )
                    if dom_metrics.get("overflow"):
                        findings.append({"code": "HORIZONTAL_OVERFLOW", "severity": "HIGH", "route": route, "viewport": vp_name, "detail": "scrollWidth exceeds innerWidth"})
                    if vp_name == "mobile" and dom_metrics.get("smallCount", 0) > 0:
                        findings.append({"code": "SMALL_WEB_TAP_TARGET", "severity": "MEDIUM", "route": route, "viewport": vp_name, "detail": f"Elements <44px: {dom_metrics['smallSample']}"})

                    safe_route = re.sub(r"[^a-zA-Z0-9_-]", "_", route.strip("/") or "home")
                    shot = out_dir / f"web_{safe_route}_{vp_name}.png"
                    page.screenshot(path=str(shot), full_page=False)
                    screenshots.append(str(shot))

                for err in console_errors + page_errors:
                    findings.append({"code": "BROWSER_CONSOLE_ERROR", "severity": "HIGH", "route": "session", "viewport": vp_name, "detail": err[:300]})
                page.close()
        finally:
            browser.close()

    blocking = sum(1 for f in findings if f["severity"] in {"HIGH", "MEDIUM"})
    return {
        "browser_audit_executed": True,
        "passed": blocking == 0,
        "blocking_findings": blocking,
        "findings": findings,
        "screenshots": screenshots,
    }


def run_web_project_audit(
    web_dir: Path,
    *,
    url: Optional[str] = None,
    routes: Optional[List[str]] = None,
    out_dir: Path = Path(".uniforge_previews/web"),
) -> Dict[str, Any]:
    """Run static TypeScript/lint checks plus optional live URL & headless multi-viewport audit."""
    resolved_dir = Path(web_dir).resolve()
    static_res = _run_static_web_checks(resolved_dir)
    target_routes = routes or discover_nextjs_routes(resolved_dir)

    html_findings: List[Dict[str, Any]] = []
    browser_res: Dict[str, Any] = {"browser_audit_executed": False, "reason": "No --url supplied"}

    if url:
        opener = build_opener()
        for route in target_routes:
            target = url.rstrip("/") + route
            if urlparse(target).scheme not in {"http", "https"}:
                html_findings.append({"code": "INVALID_URL_SCHEME", "severity": "HIGH", "route": route, "detail": f"Unsupported scheme for {target}"})
                continue
            try:
                with opener.open(target, timeout=10) as resp:
                    body = resp.read().decode("utf-8", errors="ignore")
                html_res = audit_html_document(body, route=route)
                html_findings.extend(html_res["findings"])
            except (URLError, OSError) as exc:
                html_findings.append({"code": "URL_UNREACHABLE", "severity": "HIGH", "route": route, "detail": str(exc)})
        browser_res = _run_playwright_viewport_audit(url, target_routes, Path(out_dir).resolve())

    static_ok = (static_res["tsc_passed"] is not False) and (static_res["lint_passed"] is not False) and not static_res["errors"]
    html_blocking = sum(1 for f in html_findings if f["severity"] in {"HIGH", "MEDIUM"})
    browser_ok = browser_res.get("passed", True) if browser_res.get("browser_audit_executed") else True

    return {
        "passed": static_ok and html_blocking == 0 and browser_ok,
        "web_dir": str(resolved_dir),
        "routes_checked": target_routes,
        "static_checks": static_res,
        "html_findings": html_findings,
        "browser_audit": browser_res,
    }
