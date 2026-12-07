"""Tests for UniGov 2.1 UG-001: Quality Gate Integrity & Fail-Closed Enforcement."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from unigov.db import init_schema
from unigov.executor import _preview_and_apply_plan
from unigov.models import AgentExecutionPlan, FilePatch
from unigov.reviewer import QualityGateResult, review_execution_plan


def _make_plan(file_path: str, content: str) -> AgentExecutionPlan:
    return AgentExecutionPlan(
        reasoning="UG-001 test plan",
        patches=[
            FilePatch(
                file_path=file_path,
                explanation="Test patch",
                is_new_file=True,
                new_file_content=content,
            )
        ],
    )


def _make_baseline_db(tmp_path: Path, baseline_file: str = "src/core/ledger.py") -> sqlite3.Connection:
    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    conn.execute(
        "INSERT INTO tasks (task_id, level, title, description, is_baseline, subsystem, target_files_json, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ("M0-MOD-LEDGER", "MODULE", "Baseline Ledger", "Baseline module", 1, "CORE", json.dumps([baseline_file]), "COMPLETED"),
    )
    conn.commit()
    return conn


def test_acc001_financial_violation_blocks_patch() -> None:
    plan = _make_plan("src/billing/invoice.py", "def total(paise: int) -> float:\n    return paise * 0.18\n")
    res = review_execution_plan(plan, require_baseline_check=False)
    assert len(res.financial_violations) >= 1
    assert res.passed is False
    assert res.risk_level == "HIGH"


def test_m0_baseline_tripwire_alert_blocks_patch(tmp_path: Path) -> None:
    conn = _make_baseline_db(tmp_path, "src/core/ledger.py")
    try:
        plan = _make_plan("src/core/ledger.py", "def ok() -> int:\n    return 1\n")
        res = review_execution_plan(plan, conn=conn)
        assert len(res.tripwire_alerts) == 1
        assert res.passed is False
        assert res.risk_level == "HIGH"
    finally:
        conn.close()


def test_baseline_checker_exception_fails_closed(tmp_path: Path, monkeypatch) -> None:
    conn = _make_baseline_db(tmp_path)
    try:
        def _boom(_paths, _conn):
            raise RuntimeError("corrupt baseline index")

        monkeypatch.setattr("unigov.baseline.check_baseline_tripwire", _boom)
        plan = _make_plan("src/app/clean.py", "def ok() -> int:\n    return 1\n")
        res = review_execution_plan(plan, conn=conn)
        assert len(res.checker_failures) == 1
        assert "corrupt baseline index" in res.checker_failures[0]
        assert res.passed is False
        assert res.risk_level == "HIGH"
    finally:
        conn.close()


def test_clean_patch_fails_closed_without_conn_by_default_and_passes_with_conn_or_opt_out(tmp_path: Path) -> None:
    conn = _make_baseline_db(tmp_path, "src/core/ledger.py")
    try:
        plan = _make_plan("src/feature/greeter.py", "def greet(name: str) -> str:\n    return f'Hello {name}'\n")
        res_default_no_conn = review_execution_plan(plan, workspace_root=tmp_path)
        assert res_default_no_conn.passed is False
        assert len(res_default_no_conn.checker_failures) == 1

        res_opt_out = review_execution_plan(plan, require_baseline_check=False, workspace_root=tmp_path)
        assert res_opt_out.passed is True
        assert res_opt_out.checker_failures == []

        res_with_conn = review_execution_plan(plan, conn=conn, workspace_root=tmp_path)
        assert res_with_conn.passed is True
        assert res_with_conn.checker_failures == []
    finally:
        conn.close()


def test_multiple_findings_preserved_together(tmp_path: Path) -> None:
    conn = _make_baseline_db(tmp_path, "src/billing/pos_core.py")
    try:
        plan = _make_plan(
            "src/billing/pos_core.py",
            "# noqa\nKEY = '" + "AIza" + "SyFakeSignature123'\ntax = amount * 0.18\n",
        )
        res = review_execution_plan(plan, conn=conn)
        assert len(res.suppression_violations) >= 1
        assert len(res.secret_violations) >= 1
        assert len(res.financial_violations) >= 1
        assert len(res.tripwire_alerts) == 1
        assert res.passed is False
    finally:
        conn.close()


def test_preview_and_apply_passes_conn_and_blocks_baseline_patch(tmp_path: Path, monkeypatch) -> None:
    conn = _make_baseline_db(tmp_path, "src/core/ledger.py")
    try:
        plan = _make_plan("src/core/ledger.py", "def ok() -> int:\n    return 1\n")

        def _unexpected_confirm(*_args, **_kwargs):
            raise AssertionError("typer.confirm must not be called when quality gate fails")

        monkeypatch.setattr("unigov.executor.typer.confirm", _unexpected_confirm)
        applied = _preview_and_apply_plan(conn, "T-BASE-1", plan)
        assert applied is False
    finally:
        conn.close()


def test_quality_gate_result_checker_failures_blocks_directly() -> None:
    res = QualityGateResult(
        files_touched=1,
        insertions=1,
        deletions=0,
        suppression_violations=[],
        secret_violations=[],
        financial_violations=[],
        risk_level="HIGH",
        tripwire_alerts=[],
        checker_failures=["checker unavailable"],
    )
    assert res.passed is False


def test_preview_and_apply_fails_closed_when_conn_is_none(monkeypatch) -> None:
    plan = _make_plan("src/feature/greeter.py", "def greet(name: str) -> str:\n    return f'Hello {name}'\n")

    def _unexpected_confirm(*_args, **_kwargs):
        raise AssertionError("typer.confirm must not be called when baseline verification is unavailable")

    monkeypatch.setattr("unigov.executor.typer.confirm", _unexpected_confirm)
    applied = _preview_and_apply_plan(None, "T-NO-CONN", plan)
    assert applied is False


def test_malformed_baseline_target_files_json_fails_closed(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, is_baseline, subsystem, target_files_json, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("M0-MOD-BAD", "MODULE", "Malformed", "Bad JSON", 1, "CORE", "{not-valid-json", "COMPLETED"),
        )
        conn.commit()
        plan = _make_plan("src/feature/greeter.py", "def greet() -> str:\n    return 'hi'\n")
        res = review_execution_plan(plan, conn=conn)
        assert res.passed is False
        assert len(res.checker_failures) == 1
    finally:
        conn.close()


def test_missing_tasks_table_fails_closed(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "empty.db")
    conn.row_factory = sqlite3.Row
    try:
        plan = _make_plan("src/feature/greeter.py", "def greet() -> str:\n    return 'hi'\n")
        res = review_execution_plan(plan, conn=conn)
        assert res.passed is False
        assert len(res.checker_failures) == 1
        assert "no such table: tasks" in res.checker_failures[0]
    finally:
        conn.close()


def test_uninitialized_baseline_state_returns_no_alerts(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "uninitialized.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        plan = _make_plan("src/feature/greeter.py", "def greet() -> str:\n    return 'hi'\n")
        res = review_execution_plan(plan, conn=conn, workspace_root=tmp_path)
        assert res.tripwire_alerts == []
        assert res.checker_failures == []
        assert res.passed is True
    finally:
        conn.close()


def test_initialized_baseline_with_missing_module_records_fails_closed(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "incomplete_baseline.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, is_baseline, target_files_json, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("M0-BASELINE", "MILESTONE", "Verified Legacy", "Baseline milestone", 1, json.dumps([]), "COMPLETED"),
        )
        conn.commit()
        plan = _make_plan("src/feature/greeter.py", "def greet() -> str:\n    return 'hi'\n")
        res = review_execution_plan(plan, conn=conn)
        assert res.passed is False
        assert len(res.checker_failures) == 1
        assert "no baseline MODULE records" in res.checker_failures[0]
    finally:
        conn.close()


def test_baseline_dict_instead_of_list_fails_closed(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "dict_baseline.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, is_baseline, subsystem, target_files_json, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("M0-MOD-DICT", "MODULE", "Dict Module", "Invalid dict", 1, "CORE", json.dumps({"src/core/ledger.py": True}), "COMPLETED"),
        )
        conn.commit()
        plan = _make_plan("src/core/ledger.py", "def ok() -> int:\n    return 1\n")
        res = review_execution_plan(plan, conn=conn)
        assert res.passed is False
        assert len(res.checker_failures) == 1
        assert "must be a JSON list" in res.checker_failures[0]
    finally:
        conn.close()


def test_baseline_invalid_list_entries_fail_closed(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "bad_entries.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, is_baseline, subsystem, target_files_json, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("M0-MOD-ENTRIES", "MODULE", "Bad Entries", "Invalid items", 1, "CORE", json.dumps(["src/ok.py", 123]), "COMPLETED"),
        )
        conn.commit()
        plan = _make_plan("src/feature/greeter.py", "def greet() -> str:\n    return 'hi'\n")
        res = review_execution_plan(plan, conn=conn)
        assert res.passed is False
        assert len(res.checker_failures) == 1
        assert "non-empty string" in res.checker_failures[0]
    finally:
        conn.close()
