"""Tests for UniForge staged diagnostic engine (DEF-04)."""

import json
from pathlib import Path
from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.doctor import (
    check_dependency_dag,
    check_packages_integrity,
    check_runtime_data_governance,
)


def _make_min_core(root: Path) -> None:
    core = root / "src" / "uniforge"
    core.mkdir(parents=True, exist_ok=True)
    (core / "cli.py").write_text('"""Core CLI."""\n', encoding="utf-8")


def test_real_monorepo_packages_and_dag_pass():
    pkg_res = check_packages_integrity()
    assert pkg_res["passed"] is True
    dag_res = check_dependency_dag()
    assert dag_res["passed"] is True
    assert "0 cycles" in dag_res["details"]


def test_doctor_catches_simulated_broken_package(tmp_path: Path):
    _make_min_core(tmp_path)
    broken_pkg = tmp_path / "packages" / "brokenpkg"
    (broken_pkg / "src" / "brokenpkg").mkdir(parents=True)
    (broken_pkg / "pyproject.toml").write_text('[project]\nname = "brokenpkg"\n', encoding="utf-8")
    (broken_pkg / "src" / "brokenpkg" / "__init__.py").write_text("def bad(:\n", encoding="utf-8")

    res = check_packages_integrity(suite_root=tmp_path, verify_imports=False)
    assert res["passed"] is False
    assert "brokenpkg" in res["details"]
    assert "syntax error" in res["details"]


def test_doctor_catches_missing_package_init(tmp_path: Path):
    _make_min_core(tmp_path)
    pkg = tmp_path / "packages" / "empty_pkg"
    pkg.mkdir(parents=True)
    (pkg / "pyproject.toml").write_text('[project]\nname = "empty_pkg"\n', encoding="utf-8")

    res = check_packages_integrity(suite_root=tmp_path, verify_imports=False)
    assert res["passed"] is False
    assert "empty_pkg" in res["details"]


def test_doctor_catches_simulated_dependency_cycle(tmp_path: Path):
    pkg_a = tmp_path / "packages" / "pkg_a" / "src" / "pkg_a"
    pkg_b = tmp_path / "packages" / "pkg_b" / "src" / "pkg_b"
    pkg_a.mkdir(parents=True)
    pkg_b.mkdir(parents=True)
    (pkg_a / "__init__.py").write_text("import pkg_b\n", encoding="utf-8")
    (pkg_b / "__init__.py").write_text("import pkg_a\n", encoding="utf-8")

    res = check_dependency_dag(suite_root=tmp_path)
    assert res["passed"] is False
    assert "pkg_a" in res["details"] and "pkg_b" in res["details"]


def test_doctor_cli_json_reports_failure_on_broken_monorepo(tmp_path: Path, monkeypatch):
    _make_min_core(tmp_path)
    broken_pkg = tmp_path / "packages" / "brokenpkg"
    (broken_pkg / "src" / "brokenpkg").mkdir(parents=True)
    (broken_pkg / "pyproject.toml").write_text('[project]\nname = "brokenpkg"\n', encoding="utf-8")
    (broken_pkg / "src" / "brokenpkg" / "__init__.py").write_text("def bad(:\n", encoding="utf-8")

    monkeypatch.setattr("uniforge.doctor.SUITE_ROOT", tmp_path)
    res = CliRunner().invoke(app, ["doctor", "--json"])
    assert res.exit_code == 1
    payload = json.loads(res.stdout)
    assert payload["passed"] is False
    assert any(not c["passed"] and "brokenpkg" in c["details"] for c in payload["checks"])


def test_runtime_data_governance_catches_insecure_key_mode(tmp_path: Path):
    import sqlite3

    uniexec_dir = tmp_path / ".uniexec"
    uniexec_dir.mkdir(parents=True)
    db_path = uniexec_dir / "audit.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
    db_path.chmod(0o600)

    key_path = uniexec_dir / "signing.key"
    key_path.write_text("secret", encoding="utf-8")
    key_path.chmod(0o644)

    res = check_runtime_data_governance(home_dir=tmp_path)
    assert res["passed"] is False
    assert "signing.key" in res["details"]

    key_path.chmod(0o600)
    ok_res = check_runtime_data_governance(home_dir=tmp_path)
    assert ok_res["passed"] is True


def test_flagship_engines_and_vision_north_star():
    from uniforge.doctor import check_flagship_engines, check_uniskill_runner, check_vision_north_star

    cap = check_flagship_engines()
    assert cap["passed"] is True
    assert "11 capabilities" in cap["details"]
    assert "UniReview" in cap["details"]
    assert "UiDesigner" in cap["details"]

    vis = check_vision_north_star()
    assert vis["passed"] is True

    runner = check_uniskill_runner()
    assert runner["passed"] is True


def test_cli_vision_and_version_commands():
    ver = CliRunner().invoke(app, ["version"])
    assert ver.exit_code == 0
    assert "11 capabilities" in " ".join(ver.stdout.split())

    vis = CliRunner().invoke(app, ["vision"])
    assert vis.exit_code == 0
    assert "UniForge North Star Vision RAG" in " ".join(vis.stdout.split())
