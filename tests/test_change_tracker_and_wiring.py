"""Tests for UniForge change-reason tracker, live Firebase readiness audit, and Kotlin wiring graph."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from uniforge.change_tracker import (
    record_file_change,
    record_git_commit,
    scan_uncommitted_changes,
)
from uniforge.firebase_audit import audit_firebase_project
from uniforge.kotlin_wiring import build_kotlin_wiring_graph
from uniforge.workspace import install_git_hooks


def _init_temp_git_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "-C", str(tmp_path), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "test@uniforge.local"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "UniForge Test"], check=True, capture_output=True)
    sample = tmp_path / "App.kt"
    sample.write_text("fun main() = println(1)\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "App.kt"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "initial commit"], check=True, capture_output=True)
    return sample


def test_git_hooks_install_pre_and_post_commit(tmp_path: Path) -> None:
    _init_temp_git_repo(tmp_path)
    assert install_git_hooks(tmp_path) is True
    assert (tmp_path / ".git" / "hooks" / "pre-commit").is_file()
    post_hook = tmp_path / ".git" / "hooks" / "post-commit"
    assert post_hook.is_file()
    assert "uniforge record-commit" in post_hook.read_text(encoding="utf-8")


def test_change_tracker_records_uncommitted_and_commit_reason(tmp_path: Path, monkeypatch) -> None:
    sample = _init_temp_git_repo(tmp_path)
    monkeypatch.setattr("uniforge.change_tracker._sync_memory_for_repo", lambda *a, **kw: 1)

    sample.write_text("fun main() = println(2)\n", encoding="utf-8")
    res_file = record_file_change(tmp_path, "App.kt", reason="Testing diff capture", refresh_memory=False)
    assert res_file["added"] == 1
    assert res_file["deleted"] == 1
    assert res_file["reason"] == "Testing diff capture"

    uncommitted = scan_uncommitted_changes(tmp_path, reason="pre-commit scan")
    assert "App.kt" in uncommitted["changed_files"]

    subprocess.run(["git", "-C", str(tmp_path), "add", "App.kt"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "fix: print 2 instead of 1"], check=True, capture_output=True)
    res_commit = record_git_commit(tmp_path, "HEAD")
    assert res_commit["status"] == "RECORDED"
    assert "print 2 instead of 1" in res_commit["reason"]
    assert res_commit["files_count"] == 1

    log_lines = (tmp_path / ".unigov" / "change_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(log_lines) >= 3
    last = json.loads(log_lines[-1])
    assert last["kind"] == "GIT_COMMIT"


def test_firebase_live_readiness_detects_missing_owner_and_passes_when_present(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "google-services.json").write_text(
        json.dumps({"project_info": {"project_id": "demo-proj"}}),
        encoding="utf-8",
    )
    (tmp_path / "firestore.rules").write_text(
        """
        rules_version = '2';
        service cloud.firestore {
          match /databases/{database}/documents {
            function isStoreMember(storeId) { return true; }
            match /stores/{storeId} {
              allow read: if isStoreMember(storeId);
              match /invoices/{id} { allow read: if isStoreMember(storeId); }
            }
          }
        }
        """,
        encoding="utf-8",
    )
    monkeypatch.setattr("uniforge.firebase_audit._load_firebase_cli_token", lambda: "fake-token")

    # Case 1: Missing ownerUid and 0 ACTIVE members -> CRITICAL FB-LIVE-001
    monkeypatch.setattr(
        "uniforge.firebase_audit._firestore_get_json",
        lambda url, tok: {"fields": {}} if "/members" not in url else {"documents": []},
    )
    fail_report = audit_firebase_project(tmp_path, check_live=True, store_id="UNIRETAIL-01")
    assert fail_report.passed is False
    assert any(f.rule_id == "FB-LIVE-001" and f.severity == "CRITICAL" for f in fail_report.findings)

    # Case 2: ownerUid present -> PASS
    monkeypatch.setattr(
        "uniforge.firebase_audit._firestore_get_json",
        lambda url, tok: {"fields": {"ownerUid": {"stringValue": "uid-1"}}} if "/members" not in url else {"documents": []},
    )
    pass_report = audit_firebase_project(tmp_path, check_live=True, store_id="UNIRETAIL-01")
    assert pass_report.passed is True
    assert pass_report.live_checks.get("has_owner_uid") is True


def test_kotlin_wiring_graph_extracts_all_layers(tmp_path: Path) -> None:
    src = tmp_path / "app" / "src" / "main" / "java"
    src.mkdir(parents=True)
    (src / "SalesInvoiceEntity.kt").write_text(
        '@Entity(tableName = "sales_invoices")\ndata class SalesInvoiceEntity(val id: String)\n',
        encoding="utf-8",
    )
    (src / "SalesInvoiceDao.kt").write_text(
        "@Dao\ninterface SalesInvoiceDao { fun getAll(): List<SalesInvoiceEntity> }\n",
        encoding="utf-8",
    )
    (src / "FirestoreSyncRepository.kt").write_text(
        'class FirestoreSyncRepository(private val dao: SalesInvoiceDao) { fun push() { db.collection("stores").document("x").collection("invoices") } }\n',
        encoding="utf-8",
    )
    (src / "BillingViewModel.kt").write_text(
        "class BillingViewModel(private val repo: FirestoreSyncRepository, private val dao: SalesInvoiceDao)\n",
        encoding="utf-8",
    )
    (src / "BillingScreen.kt").write_text(
        "@Composable\nfun BillingScreen(vm: BillingViewModel) {}\n",
        encoding="utf-8",
    )

    graph = build_kotlin_wiring_graph(tmp_path, write_output=True)
    assert graph["counts"]["screens"] == 1
    assert graph["counts"]["viewmodels"] == 1
    assert graph["counts"]["repositories"] == 1
    assert graph["counts"]["daos"] == 1
    assert graph["counts"]["entities"] == 1
    assert (tmp_path / ".unigov" / "wiring_graph.json").is_file()

    wiring = {item["name"]: item for item in graph["wiring"]}
    assert "BillingViewModel" in wiring["BillingScreen"]["uses_viewmodels"]
    assert "FirestoreSyncRepository" in wiring["BillingViewModel"]["uses_repositories"]
    assert "SalesInvoiceDao" in wiring["FirestoreSyncRepository"]["uses_daos"]
    assert "invoices" in wiring["FirestoreSyncRepository"]["firestore_collections"]
    assert "SalesInvoiceEntity" in wiring["SalesInvoiceDao"]["uses_entities"]
