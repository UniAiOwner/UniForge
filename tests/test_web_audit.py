"""Tests for Plan #5: Web static, SSR HTML, and headless multi-viewport audit gate."""

from __future__ import annotations

from pathlib import Path

from uniforge.web_audit import audit_html_document, discover_nextjs_routes, run_web_project_audit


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
