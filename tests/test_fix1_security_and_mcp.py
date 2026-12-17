"""Regression tests for Fix #1: Attestation decision binding, MCP bwrap adapter, and sys.argv injection."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from univerify.gatekeeper import Gatekeeper
from uniskill.runner import UniExecEngineAdapter
from unigov.mcp import handle_uniskill_run_script


def test_gatekeeper_binds_decision_status_to_attestation():
    """Attestation signed_payload decision must match gate_res.decision_status when verification fails."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    gk = Gatekeeper()
    bad_code = "def f() -> int:\n    while True:\n        x = 1\n    return 0\n"
    key = Ed25519PrivateKey.generate()
    res, _, attestation = gk.verify_code_with_evidence(
        bad_code, filename="bad.py", signing_key=key
    )
    assert not res.is_passed
    assert attestation.signed is True
    assert attestation.signed_payload is not None
    assert attestation.signed_payload["verification"]["decision"] == res.decision_status
    assert attestation.signed_payload["verification"]["decision"] != "PASS"


def test_uniexec_adapter_injects_sys_argv(tmp_path: Path):
    """UniExecEngineAdapter must inject sys.argv when non-empty args are provided."""
    script = tmp_path / "echo_args.py"
    script.write_text("import sys\nprint(sys.argv[1:])\n", encoding="utf-8")

    captured = {}

    from uniexec.models import ExecutionStatus

    class _DummyEngineTyped:
        backend = SimpleNamespace(config=SimpleNamespace(workspace_ro_dir=None))

        def execute(self, request, context):
            captured["source"] = request.source
            return SimpleNamespace(
                status=ExecutionStatus.SUCCESS,
                stdout="['--flag', '42']",
                stderr="",
                error_code=None,
                error_message=None,
            )

    adapter = UniExecEngineAdapter(_DummyEngineTyped())
    out = adapter.execute_script(
        skill_name="demo",
        script_path=script,
        args=["--flag", "42"],
        timeout=5,
    )
    assert out["success"] is True
    assert "sys.argv = ['echo_args.py', '--flag', '42']" in captured["source"]


def test_mcp_uniskill_run_script_wires_bwrap_adapter(tmp_path: Path):
    """handle_uniskill_run_script must pass create_bwrap_uniexec_adapter result and timeout=10."""
    fake_adapter = object()
    fake_skill = {"name": "demo-skill", "file_path": str(tmp_path / "SKILL.md")}

    with (
        patch("uniskill.registry.get_skill", return_value=fake_skill),
        patch("uniskill.runner.create_bwrap_uniexec_adapter", return_value=fake_adapter) as mock_bwrap,
        patch("uniskill.runner.run_skill_script", return_value={"success": True}) as mock_run,
    ):
        res = handle_uniskill_run_script(
            {"skill_name": "demo-skill", "script_name": "run.py", "args": ["--x"]}
        )

    assert res == {"success": True}
    mock_bwrap.assert_called_once_with(
        actor_id="unigov-mcp",
        workspace_ro_dir=str(tmp_path / "scripts"),
    )
    mock_run.assert_called_once_with(
        "demo-skill",
        "run.py",
        args=["--x"],
        timeout=10,
        adapter=fake_adapter,
    )
