"""Tests for UniForge Phase 1 reliability fixes: Android Gradle detection, --auto, and task-update audit."""

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner
from unigov.cli import app
from unigov.db import init_schema, update_task_metadata
from unigov.ingest import detect_android_gradle_context, normalize_verify_cmd


def test_detect_android_gradle_context_and_normalize_verify_cmd(tmp_path: Path) -> None:
    (tmp_path / "gradlew").write_text("#!/bin/sh\n", encoding="utf-8")
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    (app_dir / "build.gradle.kts").write_text(
        'plugins { id("com.android.application") }\nandroid {\n    namespace = "com.unimed.app"\n}\n',
        encoding="utf-8",
    )

    ctx = detect_android_gradle_context(tmp_path)
    assert ctx["is_android_gradle"] is True
    assert ctx["namespace"] == "com.unimed.app"
    assert ctx["unit_test_task"] == "testDebugUnitTest"

    normalized = normalize_verify_cmd("./gradlew test --tests com.unimed.app.StateMachineTest", tmp_path)
    assert normalized == "./gradlew testDebugUnitTest --tests com.unimed.app.StateMachineTest"


def test_non_android_gradle_preserves_test_cmd(tmp_path: Path) -> None:
    (tmp_path / "gradlew").write_text("#!/bin/sh\n", encoding="utf-8")
    (tmp_path / "build.gradle.kts").write_text('plugins { kotlin("jvm") }\n', encoding="utf-8")
    assert normalize_verify_cmd("./gradlew test --tests MyTest", tmp_path) == "./gradlew test --tests MyTest"


def test_update_task_metadata_audited_and_status_preserved(tmp_path: Path) -> None:
    db_path = tmp_path / "state.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    conn.execute(
        "INSERT INTO tasks (task_id, level, title, description, verify_cmd, status) VALUES (?, ?, ?, ?, ?, ?)",
        ("T-1", "TASK", "Old title", "Old desc", "./gradlew test", "READY"),
    )
    conn.commit()

    res = update_task_metadata(
        conn,
        "T-1",
        verify_cmd="./gradlew testDebugUnitTest --tests com.unimed.app.StateMachineTest",
        reason="Fix Android Gradle task name",
    )
    assert res["status"] == "READY"
    row = conn.execute("SELECT verify_cmd, status FROM tasks WHERE task_id = 'T-1'").fetchone()
    assert row["verify_cmd"] == "./gradlew testDebugUnitTest --tests com.unimed.app.StateMachineTest"
    assert row["status"] == "READY"

    audit = conn.execute(
        "SELECT check_type, passed, output_snippet FROM audit_logs WHERE task_id = 'T-1'"
    ).fetchone()
    assert audit["check_type"] == "METADATA_UPDATE"
    assert audit["passed"] == 1
    payload = json.loads(audit["output_snippet"])
    assert payload["reason"] == "Fix Android Gradle task name"
    assert payload["changes"]["verify_cmd"]["old"] == "./gradlew test"


def test_ingest_cli_supports_auto_flag() -> None:
    res = CliRunner().invoke(app, ["ingest", "--help"], env={"NO_COLOR": "1", "TERM": "dumb"})
    assert res.exit_code == 0
    assert "--yes" in res.output
    assert "--auto" in res.output
