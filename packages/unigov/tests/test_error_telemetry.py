"""Unit tests for UniGov Universal Error Telemetry, Fingerprinting, Scrubbing & Bug Bundle Export."""

import json
import zipfile
from pathlib import Path
from typer.testing import CliRunner

from unigov.cli import app
from unigov.error_telemetry import (
    capture_error,
    clear_breadcrumbs,
    export_bug_bundle,
    list_errors,
    mark_error_status,
    record_breadcrumb,
    scrub_pii,
    sync_errors_to_firebase,
)


def test_scrub_pii_redacts_secrets_emails_and_phones() -> None:
    raw = "Auth Bearer secretToken123 failed for user@example.com phone 9876543210 key AIzaSyD1234567890abcdefghij"
    cleaned = scrub_pii(raw)
    assert "secretToken123" not in cleaned
    assert "user@example.com" not in cleaned
    assert "9876543210" not in cleaned
    assert "AIzaSyD1234567890abcdefghij" not in cleaned
    assert "[REDACTED" in cleaned


def test_capture_deduplicates_and_tracks_regression(tmp_path: Path) -> None:
    (tmp_path / ".unigov").mkdir()
    clear_breadcrumbs()
    record_breadcrumb("screen_open", "BillingScreen")
    record_breadcrumb("click", "SaveInvoice")

    def _trigger_bug(msg: str) -> None:
        raise ValueError(msg)

    try:
        _trigger_bug("Invalid total for customer 9876543210")
    except ValueError as exc:
        ev1 = capture_error(exc, project_root=tmp_path, module_or_screen="BillingScreen")
        ev2 = capture_error(exc, project_root=tmp_path, module_or_screen="BillingScreen")

    assert ev1["fingerprint"] == ev2["fingerprint"]
    assert ev2["occurrence_count"] == 2
    assert "9876543210" not in ev2["message"]
    assert len(ev2["breadcrumbs"]) == 2

    # Mark FIXED then trigger again -> REGRESSION
    assert mark_error_status(ev1["fingerprint"], "FIXED", project_root=tmp_path)
    try:
        _trigger_bug("Invalid total again")
    except ValueError as exc:
        ev3 = capture_error(exc, project_root=tmp_path, module_or_screen="BillingScreen")

    assert ev3["fingerprint"] == ev1["fingerprint"]
    assert ev3["status"] == "REGRESSION"
    assert len(list_errors(project_root=tmp_path, status_filter="REGRESSION")) == 1


def test_export_bug_bundle_and_offline_firebase_sync(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / ".unigov").mkdir()
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)

    capture_error("Sample runtime error", project_root=tmp_path, module_or_screen="CLI")
    sync_res = sync_errors_to_firebase(project_root=tmp_path)
    assert sync_res["skipped"] is True

    bundle = export_bug_bundle(project_root=tmp_path)
    assert bundle.exists()
    with zipfile.ZipFile(bundle, "r") as zf:
        names = set(zf.namelist())
        assert {"summary.md", "events.json", "metadata.json"}.issubset(names)
        events = json.loads(zf.read("events.json"))
        assert len(events) == 1


def test_errors_and_bug_bundle_cli_registered() -> None:
    runner = CliRunner()
    r1 = runner.invoke(app, ["errors", "--help"])
    r2 = runner.invoke(app, ["bug-bundle", "--help"])
    assert r1.exit_code == 0
    assert r2.exit_code == 0
