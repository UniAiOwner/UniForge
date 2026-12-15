"""Tests for Plan #5: Web static, SSR HTML, and headless multi-viewport audit gate."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, Dict, List

import pytest

from uniforge.web_audit import (
    _run_playwright_viewport_audit,
    _run_static_web_checks,
    audit_html_document,
    discover_nextjs_routes,
    run_web_project_audit,
)


def test_discover_nextjs_routes_skips_route_groups_and_dynamic_segments(tmp_path: Path) -> None:
    (tmp_path / "src" / "app" / "(auth)" / "login").mkdir(parents=True)
    (tmp_path / "src" / "app" / "(auth)" / "login" / "page.tsx").write_text("export default function P(){}", encoding="utf-8")
    (tmp_path / "src" / "app" / "invoices" / "[id]").mkdir(parents=True)
    (tmp_path / "src" / "app" / "invoices" / "[id]" / "page.tsx").write_text("export default function D(){}", encoding="utf-8")
    (tmp_path / "src" / "app" / "page.tsx").write_text("export default function H(){}", encoding="utf-8")

    routes = discover_nextjs_routes(tmp_path)
    assert "/" in routes
    assert "/login" in routes
    assert all("[" not in r for r in routes)


def test_audit_html_document_passes_clean_and_flags_errors() -> None:
    clean = (
        "<!doctype html><html lang='en'><head><meta name='viewport' content='width=device-width, initial-scale=1'></head>"
        "<body><img src='/a.png' alt='Logo'><button>Submit</button></body></html>"
    )
    res_ok = audit_html_document(clean, route="/")
    assert res_ok["passed"] is True
    assert res_ok["blocking_findings"] == 0

    broken = "<html><body>Application error: a client-side exception has occurred<img src='/x.png'><button></button></body></html>"
    res_bad = audit_html_document(broken, route="/pos")
    codes = {f["code"] for f in res_bad["findings"]}
    assert res_bad["passed"] is False
    assert "NEXT_RUNTIME_ERROR_OVERLAY" in codes
    assert "MISSING_VIEWPORT_META" in codes
    assert "IMG_MISSING_ALT" in codes
    assert "BUTTON_MISSING_LABEL" in codes


def test_run_web_project_audit_reports_browser_not_executed_when_no_url(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text('{"name":"demo-web","scripts":{}}', encoding="utf-8")
    res = run_web_project_audit(tmp_path)
    assert res["passed"] is True
    assert res["browser_audit"]["browser_audit_executed"] is False



def test_run_static_web_checks_success_and_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "package.json").write_text('{"name":"demo-web","scripts":{"lint":"eslint ."}}', encoding="utf-8")
    (tmp_path / "tsconfig.json").write_text("{}", encoding="utf-8")

    monkeypatch.setattr("uniforge.web_audit.shutil.which", lambda name: f"/usr/bin/{name}")

    calls: List[List[str]] = []

    def fake_run_ok(cmd: List[str], **_kwargs: Any) -> SimpleNamespace:
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("uniforge.web_audit.subprocess.run", fake_run_ok)
    ok = _run_static_web_checks(tmp_path)
    assert ok["tsc_passed"] is True
    assert ok["lint_passed"] is True
    assert ok["errors"] == []
    assert any("tsc" in c for c in calls)
    assert any("lint" in c for c in calls)

    def fake_run_fail(cmd: List[str], **_kwargs: Any) -> SimpleNamespace:
        if "tsc" in cmd:
            return SimpleNamespace(returncode=1, stdout="TS2322 type error", stderr="")
        return SimpleNamespace(returncode=1, stdout="", stderr="ESLint error")

    monkeypatch.setattr("uniforge.web_audit.subprocess.run", fake_run_fail)
    bad = _run_static_web_checks(tmp_path)
    assert bad["tsc_passed"] is False
    assert bad["lint_passed"] is False
    assert len(bad["errors"]) == 2
    assert any("tsc failed" in e for e in bad["errors"])
    assert any("npm run lint failed" in e for e in bad["errors"])


def _install_fake_playwright(
    monkeypatch: pytest.MonkeyPatch,
    *,
    status: int = 200,
    overflow: bool = False,
    small_count: int = 0,
    console_error: str | None = None,
) -> List[Dict[str, int]]:
    recorded_viewports: List[Dict[str, int]] = []

    class FakePage:
        def __init__(self, viewport: Dict[str, int]) -> None:
            self.viewport = viewport
            self._handlers: Dict[str, Any] = {}

        def on(self, event: str, handler: Any) -> None:
            self._handlers[event] = handler

        def goto(self, _url: str, **_kwargs: Any) -> SimpleNamespace:
            if console_error and "console" in self._handlers:
                self._handlers["console"](SimpleNamespace(type="error", text=console_error))
            return SimpleNamespace(status=status)

        def evaluate(self, _script: str) -> Dict[str, Any]:
            return {
                "overflow": overflow,
                "smallCount": small_count,
                "smallSample": ["Go"] if small_count > 0 else [],
            }

        def screenshot(self, path: str, full_page: bool = False) -> None:
            assert full_page is False
            Path(path).write_bytes(b"PNG")

        def close(self) -> None:
            pass

    class FakeBrowser:
        def new_page(self, viewport: Dict[str, int]) -> FakePage:
            recorded_viewports.append(viewport)
            return FakePage(viewport)

        def close(self) -> None:
            pass

    class FakePlaywrightCtx:
        def __enter__(self) -> SimpleNamespace:
            return SimpleNamespace(chromium=SimpleNamespace(launch=lambda headless=True: FakeBrowser()))

        def __exit__(self, *_args: Any) -> None:
            pass

    fake_pkg = ModuleType("playwright")
    fake_sync_api = ModuleType("playwright.sync_api")
    fake_sync_api.sync_playwright = lambda: FakePlaywrightCtx()  # type: ignore[attr-defined]
    fake_pkg.sync_api = fake_sync_api  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "playwright", fake_pkg)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake_sync_api)
    return recorded_viewports


def test_run_playwright_viewport_audit_pass_and_findings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    viewports_ok = _install_fake_playwright(monkeypatch, status=200, overflow=False, small_count=0)
    res_ok = _run_playwright_viewport_audit("http://127.0.0.1:3000", ["/"], tmp_path / "shots_ok")
    assert res_ok["browser_audit_executed"] is True
    assert res_ok["passed"] is True
    assert res_ok["blocking_findings"] == 0
    assert viewports_ok == [{"width": 390, "height": 844}, {"width": 1440, "height": 900}]
    assert len(res_ok["screenshots"]) == 2
    assert any("mobile" in s for s in res_ok["screenshots"])
    assert any("desktop" in s for s in res_ok["screenshots"])

    viewports_bad = _install_fake_playwright(
        monkeypatch,
        status=500,
        overflow=True,
        small_count=1,
        console_error="Uncaught TypeError: boom",
    )
    res_bad = _run_playwright_viewport_audit("http://127.0.0.1:3000", ["/pos"], tmp_path / "shots_bad")
    assert res_bad["browser_audit_executed"] is True
    assert res_bad["passed"] is False
    assert viewports_bad == [{"width": 390, "height": 844}, {"width": 1440, "height": 900}]
    codes = {f["code"] for f in res_bad["findings"]}
    assert {"HTTP_ERROR", "HORIZONTAL_OVERFLOW", "SMALL_WEB_TAP_TARGET", "BROWSER_CONSOLE_ERROR"}.issubset(codes)
