"""ODE-016: UniExec Governed Sandbox Execution Integration & Security Validation."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from uniforge.cli import app as uniforge_cli_app
from unigov.db import get_db, init_workspace_folders
from unigov.turn_ledger import AgentTurnLedger
from unigov.unified_invocation import (
    CLIInvocationAdapter,
    CapabilityRegistry,
    CapabilitySpec,
    InvocationStatus,
    PrincipalType,
    UnifiedInvocationDispatcher,
    build_default_dispatcher,
)


def _init_ws(tmp_path: Path) -> Path:
    ws = tmp_path / "ws"
    ws.mkdir(parents=True, exist_ok=True)
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()
    (ws / "sample.py").write_text("VALUE = 42\n", encoding="utf-8")
    return ws


def test_01_live_bwrap_sandbox_execution_and_pid_namespace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _init_ws(tmp_path)
    res = CLIInvocationAdapter(build_default_dispatcher(ws)).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "sample.py"},
    )
    assert res.status == InvocationStatus.COMPLETED, res.error
    assert res.exit_code == 0
    assert res.execution_mode_used == "SANDBOX_BWRAP"
    assert res.sandbox_evidence["backend"] == "LinuxBubblewrapBackend"
    assert res.output["pid"] == 2
    assert res.output["bytes"] == len("VALUE = 42\n")


def test_02_host_vs_sandbox_execution_mode_separation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _init_ws(tmp_path)
    disp = build_default_dispatcher(ws)
    host_res = CLIInvocationAdapter(disp).invoke(capability_id="unigov.status")
    sbx_res = CLIInvocationAdapter(disp).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "sample.py"},
    )
    assert host_res.execution_mode_used == "HOST"
    assert host_res.sandbox_evidence == {}
    assert sbx_res.execution_mode_used == "SANDBOX_BWRAP"
    assert sbx_res.sandbox_evidence["backend"] == "LinuxBubblewrapBackend"


def test_03_host_fallback_prohibited_when_sandbox_disabled_or_preflight_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _init_ws(tmp_path)
    disp = build_default_dispatcher(ws)
    disp.sandbox_enabled = False
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "sample.py"},
    )
    assert res.status == InvocationStatus.FAILED
    assert res.execution_mode_used == "NONE"
    assert res.error is not None
    assert res.error.code == "SANDBOX_UNAVAILABLE"

    class _BadBackend:
        def preflight(self):
            return SimpleNamespace(
                ready=False,
                failures=[SimpleNamespace(name="bwrap", detail="missing")],
            )

    disp2 = build_default_dispatcher(ws)
    disp2.sandbox_backend_factory = lambda _root, _to: _BadBackend()
    res2 = CLIInvocationAdapter(disp2).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "sample.py"},
    )
    assert res2.status == InvocationStatus.FAILED
    assert res2.execution_mode_used == "NONE"
    assert res2.error is not None
    assert res2.error.code == "SANDBOX_PREFLIGHT_FAILED"


def test_04_unauthenticated_rejected_before_sandbox(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    res = CLIInvocationAdapter(build_default_dispatcher(ws)).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "sample.py"},
        principal_type=PrincipalType.UNAUTHENTICATED,
    )
    assert res.status == InvocationStatus.DENIED
    assert res.execution_mode_used == "NONE"
    assert res.error is not None
    assert res.error.code == "UNAUTHENTICATED_CALLER"


def test_05_workspace_traversal_rejected_before_sandbox(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    res = CLIInvocationAdapter(build_default_dispatcher(ws)).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "../../etc/passwd"},
    )
    assert res.status == InvocationStatus.DENIED
    assert res.execution_mode_used == "NONE"
    assert res.error is not None
    assert res.error.code == "SECURITY_REJECTED"


def test_06_unapproved_host_filesystem_not_accessible_in_bwrap(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    reg = CapabilityRegistry()
    reg.register(
        CapabilitySpec(
            capability_id="test.sbx.fs_probe",
            execution_mode="SANDBOX_REQUIRED",
            sandbox_source_builder=lambda _r: "open('/etc/shadow', 'r').read()\n",
        )
    )
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.sbx.fs_probe")
    assert res.status == InvocationStatus.FAILED
    assert res.execution_mode_used == "SANDBOX_BWRAP"


def test_07_host_environment_secrets_do_not_leak_into_bwrap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOST_SECRET_API_KEY", "leak_should_not_exist")
    ws = _init_ws(tmp_path)
    reg = CapabilityRegistry()
    reg.register(
        CapabilitySpec(
            capability_id="test.sbx.env_probe",
            execution_mode="SANDBOX_REQUIRED",
            sandbox_source_builder=lambda _r: (
                "import json, os\n"
                "print(json.dumps({'leaked': 'HOST_SECRET_API_KEY' in os.environ}))\n"
            ),
        )
    )
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.sbx.env_probe")
    assert res.status == InvocationStatus.COMPLETED, res.error
    assert res.output["leaked"] is False


def test_08_workspace_is_read_only_inside_bwrap(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    reg = CapabilityRegistry()
    reg.register(
        CapabilitySpec(
            capability_id="test.sbx.ro_probe",
            execution_mode="SANDBOX_REQUIRED",
            sandbox_source_builder=lambda _r: f"open({str(ws / 'evil.txt')!r}, 'w').write('x')\n",
        )
    )
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.sbx.ro_probe")
    assert res.status == InvocationStatus.FAILED
    assert not (ws / "evil.txt").exists()


def test_09_bwrap_timeout_terminates_and_returns_timed_out(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    reg = CapabilityRegistry()
    reg.register(
        CapabilitySpec(
            capability_id="test.sbx.timeout",
            execution_mode="SANDBOX_REQUIRED",
            timeout_seconds=0.3,
            sandbox_source_builder=lambda _r: "while True:\n    pass\n",
        )
    )
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.sbx.timeout", timeout_seconds=0.3)
    assert res.status == InvocationStatus.TIMED_OUT
    assert res.exit_code == 124
    assert res.execution_mode_used == "SANDBOX_BWRAP"


def test_10_sandbox_init_failure_fails_closed(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    disp = build_default_dispatcher(ws)

    def _boom(_root: Path, _to: float):
        raise RuntimeError("bwrap init failed")

    disp.sandbox_backend_factory = _boom
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "sample.py"},
    )
    assert res.status == InvocationStatus.FAILED
    assert res.execution_mode_used == "NONE"
    assert res.error is not None
    assert res.error.code == "SANDBOX_INIT_ERROR"


def test_11_real_uniretail_khata_aging_verified_inside_bwrap() -> None:
    uniretail = Path("/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail")
    khata_rel = "app/src/main/java/com/unicore/uniretail/domain/khata/KhataAgingSummary.kt"
    if not (uniretail / khata_rel).exists():
        pytest.skip("UniRetail KhataAgingSummary.kt not present")

    res = CliRunner().invoke(
        uniforge_cli_app,
        [
            "invoke",
            "unigov.sandbox.inspect",
            "--project",
            str(uniretail),
            "--input-json",
            json.dumps({"target_path": khata_rel}),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["status"] == "COMPLETED"
    assert data["execution_mode_used"] == "SANDBOX_BWRAP"
    assert data["sandbox_evidence"]["backend"] == "LinuxBubblewrapBackend"
    assert data["output"]["pid"] == 2
    assert data["output"]["has_suppress"] is False
    assert data["output"]["has_float_double"] is False
    assert data["output"]["sha256"] == "4c025e135c9b3c9257cf117954be01e1d82bb985aa14999a4a87be9c7bbd981b"

    from unigov.db import _resolve_state_db_file

    ledger_db = _resolve_state_db_file(uniretail).parent / "turn_ledger.db"
    ledger = AgentTurnLedger(ledger_db, workspace_root=uniretail)
    ok, _ = ledger.verify_turn_integrity(data["turn_id"])
    assert ok is True


def test_12_gradle_workload_in_bwrap_fails_closed_without_host_fallback() -> None:
    """Empirically proves Android/Gradle cannot run inside the 256MB/ro/seccomp bwrap sandbox and never falls back to host."""
    uniretail = Path("/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail")
    if not (uniretail / "gradlew").exists():
        pytest.skip("UniRetail gradlew not present")

    reg = CapabilityRegistry()
    reg.register(
        CapabilitySpec(
            capability_id="uniretail.gradle.sandbox_probe",
            execution_mode="SANDBOX_REQUIRED",
            timeout_seconds=5.0,
            sandbox_source_builder=lambda _r: (
                "import subprocess\n"
                f"subprocess.run([{str(uniretail / 'gradlew')!r}, '--version'], check=True)\n"
            ),
        )
    )
    disp = UnifiedInvocationDispatcher(project_root=uniretail, registry=reg)
    res = CLIInvocationAdapter(disp).invoke(capability_id="uniretail.gradle.sandbox_probe")
    assert res.status == InvocationStatus.FAILED
    assert res.execution_mode_used == "SANDBOX_BWRAP"
    assert res.exit_code != 0
