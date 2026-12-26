"""Tests for Kotlin/Compose UniReview rules and Firebase parity auditing."""

from __future__ import annotations

from pathlib import Path

from uniforge.firebase_audit import audit_firebase_project
from uniforge.unireview import UniReviewEngine


def test_unireview_detects_kotlin_float_money_and_hardcoded_color(tmp_path: Path) -> None:
    kt_file = tmp_path / "BillingSummaryCard.kt"
    kt_file.write_text(
        """
        package com.example.ui

        import androidx.compose.ui.graphics.Color

        data class BillingSummary(val totalAmount: Double)

        fun tintColor() = Color(0xFF8B5CF6)
        """.strip(),
        encoding="utf-8",
    )

    report = UniReviewEngine().review_file(kt_file, repo_root=tmp_path)
    rule_ids = {f.rule_id for f in report.findings}
    assert "LAW-ACC-001" in rule_ids
    assert "UR-COMPOSE-001" in rule_ids
    assert report.overall_score <= 7.5


def test_unireview_detects_launched_effect_missing_store_key(tmp_path: Path) -> None:
    main_kt = tmp_path / "MainActivity.kt"
    main_kt.write_text(
        """
        val activeStoreId = syncRepo.activeStoreId
        LaunchedEffect(activeSession) {
            syncRepo.startLiveInvoiceListener(applicationContext)
        }
        """.strip(),
        encoding="utf-8",
    )

    report = UniReviewEngine().review_file(main_kt, repo_root=tmp_path)
    assert any(f.rule_id == "UR-SYNC-001" for f in report.findings)


def test_audit_firebase_flags_missing_collection_rule(tmp_path: Path) -> None:
    (tmp_path / "firestore.rules").write_text(
        """
        rules_version = '2';
        service cloud.firestore {
          match /databases/{database}/documents {
            match /stores/{storeId} {
              match /invoices/{id} {
                allow read, write: if false;
              }
            }
          }
        }
        """.strip(),
        encoding="utf-8",
    )
    (tmp_path / "firestore.indexes.json").write_text('{"indexes": []}', encoding="utf-8")
    src = tmp_path / "app" / "src" / "main" / "java"
    src.mkdir(parents=True)
    (src / "Repo.kt").write_text(
        'db.collection("stores").document(id).collection("unlisted_col")',
        encoding="utf-8",
    )

    report = audit_firebase_project(tmp_path)
    assert not report.passed
    assert "unlisted_col" in report.missing_rule_collections
    assert any(f.rule_id == "FB-RULE-001" for f in report.findings)
