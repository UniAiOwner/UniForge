"""CLI smoke tests ensuring installed sovereign entrypoints work cleanly."""

import shutil
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    ("cmd_name", "module_fallback"),
    [
        ("uniforge", "uniforge.cli"),
        ("unigov", "unigov.cli"),
        ("councils", "councils.cli"),
        ("deliberate", "councils.cli"),
        ("ui-designer", "ui_designer.cli"),
        ("uniexec", "uniexec.cli"),
    ],
)
def test_cli_entrypoints_smoke(cmd_name: str, module_fallback: str) -> None:
    exe = shutil.which(cmd_name)
    cmd = [exe, "--help"] if exe else [sys.executable, "-m", module_fallback, "--help"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=15)
    assert res.returncode == 0, f"{cmd} failed: {res.stdout}\n{res.stderr}"
