"""Unit and live Pop!_OS integration tests for runtime auto-wiring and CLI."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from uniexec import cli
from uniexec.audit import SQLiteAuditSink
from uniexec.runtime import build_default_compat_engine


def test_build_default_compat_engine_creates_durable_stores_and_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("UNIEXEC_CGROUP_PARENT", raising=False)
    monkeypatch.delenv("UNIEXEC_LIVE_CGROUP_PARENT", raising=False)
    monkeypatch.setattr("uniexec.runtime.discover_delegated_cgroup_parent", lambda: None)

    state_dir = tmp_path / "state"
    engine = build_default_compat_engine(state_dir=state_dir)
    assert (state_dir / "signing.key").is_file()
    assert (state_dir / "audit.db").is_file()
    assert (state_dir / "revocations.db").is_file()

    res = engine.execute("result = 1 + 1")
    assert res.status == "BLOCKED"


def test_cli_version_and_missing_script(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert cli.main(["version"]) == 0
    out = capsys.readouterr().out
    assert "uniexec" in out

    missing = tmp_path / "does_not_exist.py"
    assert cli.main(["run", str(missing)]) == 1


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_default_compat_engine_with_memory_rpc_and_workspace_io(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    engine = build_default_compat_engine(
        state_dir=state_dir,
        workspace_root=workspace,
        allowed_capabilities=frozenset({"memory.read", "workspace.read", "workspace.write"}),
        action_overrides={
            "memory.recall": lambda args: f"recalled:{args['query']}",
        },
        allow_unverified_for_testing=True,
    )
    res = engine.execute(
        (
            "mem = memory_recall('uniexec-v2')\n"
            "uniexec_rpc('workspace.write', {'path': 'out.txt', 'content': mem})\n"
            "saved = uniexec_rpc('workspace.read', {'path': 'out.txt'})\n"
            "result = {'recalled': saved}\n"
        ),
        timeout_seconds=5.0,
        requested_capabilities=frozenset({"memory.read", "workspace.read", "workspace.write"}),
        approved_capabilities=frozenset({"workspace.write"}),
        scope_by_capability={
            "memory.read": "default",
            "workspace.read": "workspace",
            "workspace.write": "workspace",
        },
    )
    assert res.status == "SUCCESS"
    assert res.result == {"recalled": "recalled:uniexec-v2"}
    assert (workspace / "out.txt").read_text(encoding="utf-8") == "recalled:uniexec-v2"

    key = (state_dir / "signing.key").read_bytes()
    sink = SQLiteAuditSink(str(state_dir / "audit.db"), signing_key=key)
    try:
        assert sink.verify_chain() is True
        assert sink.head().sequence >= 4
    finally:
        sink.close()


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_cli_doctor_eval_and_run(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UNICORTEX_HOME", str(tmp_path / "unicortex"))
    monkeypatch.setenv("UNIEXEC_ALLOW_UNVERIFIED_FOR_TESTING", "1")

    assert cli.main(["doctor", "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["is_healthy"] is True
    assert doc["sandbox_micro_execution"] is True

    assert cli.main(["eval", "result = 6 * 7", "--json"]) == 0
    ev = json.loads(capsys.readouterr().out)
    assert ev["status"] == "SUCCESS"
    assert ev["result"] == 42

    script = tmp_path / "sample.py"
    script.write_text("print('hi-cli')\nresult = {'ok': True}\n", encoding="utf-8")
    assert cli.main(["run", str(script), "--json"]) == 0
    rn = json.loads(capsys.readouterr().out)
    assert rn["status"] == "SUCCESS"
    assert rn["result"] == {"ok": True}
    assert rn["stdout"].strip() == "hi-cli"
