"""
UV-C1 Trusted Runtime Verification & Sandbox Isolation Tests (C1-RT-01..C1-RT-10).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from uniexec.models import ExecutionRequest
from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig
from uniexec.runtime import discover_delegated_cgroup_parent
from uniexec.trusted_runtime import (
    DEFAULT_PYTEST_RUNTIME_DIR,
    generate_runtime_manifest,
    verify_trusted_runtime,
)


def _uniexec_live_available() -> bool:
    return (
        sys.platform.startswith("linux")
        and shutil.which("bwrap") is not None
        and discover_delegated_cgroup_parent() is not None
        and DEFAULT_PYTEST_RUNTIME_DIR.exists()
    )


def _build_minimal_runtime(base_dir: Path, *, with_pytest: bool = True) -> Path:
    """Create a self-contained test runtime copy/stub under `base_dir` for unit testing."""
    rt_dir = base_dir / "python-pytest"
    bin_dir = rt_dir / "runtime" / "bin"
    py_target = next(
        (p for p in (Path("/usr/bin/python3.12"), Path("/usr/bin/python3")) if p.exists()),
        Path(sys.executable),
    )
    ver_out = subprocess.check_output(
        [
            str(py_target),
            "-c",
            "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]} {sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}')",
        ],
        text=True,
    ).strip()
    py_mm, py_ver = ver_out.split()
    site_dir = rt_dir / "runtime" / "lib" / f"python{py_mm}" / "site-packages"
    bin_dir.mkdir(parents=True, exist_ok=True)
    site_dir.mkdir(parents=True, exist_ok=True)
    (bin_dir / "python").symlink_to(py_target)
    (rt_dir / "runtime" / "pyvenv.cfg").write_text(
        f"home = {py_target.parent}\ninclude-system-site-packages = false\nversion = {py_ver}\n",
        encoding="utf-8",
    )
    (rt_dir / "requirements.lock").write_text("pytest==9.2.0\n", encoding="utf-8")

    pkgs = {"pluggy": "1.7.0", "iniconfig": "2.3.1", "packaging": "26.3", "pygments": "2.21.0"}
    if with_pytest:
        pkgs["pytest"] = "9.2.0"
    for pkg, ver in pkgs.items():
        (site_dir / pkg).mkdir(exist_ok=True)
        (site_dir / pkg / "__init__.py").write_text(f"__version__ = {ver!r}\n", encoding="utf-8")
        dist_info = site_dir / f"{pkg}-{ver}.dist-info"
        dist_info.mkdir(exist_ok=True)
        (dist_info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {pkg}\nVersion: {ver}\n",
            encoding="utf-8",
        )
    return rt_dir


def test_c1_rt_01_live_runtime_discovery_and_valid_manifest() -> None:
    if not DEFAULT_PYTEST_RUNTIME_DIR.exists():
        pytest.skip("Provisioned trusted runtime not present on this host")
    res = verify_trusted_runtime(DEFAULT_PYTEST_RUNTIME_DIR)
    assert res.valid is True
    assert res.classification == "TRUSTED"
    assert res.runtime_id == "uniexec-python-pytest"
    assert res.pytest_version == "9.2.0"
    assert Path(res.python_executable).name == "python"
    assert len(res.manifest_sha256) == 64


def test_c1_rt_02_manifest_generation_and_verification(tmp_path: Path) -> None:
    rt_dir = _build_minimal_runtime(tmp_path, with_pytest=True)
    manifest = generate_runtime_manifest(rt_dir)
    assert manifest["runtime_id"] == "uniexec-python-pytest"
    assert manifest["dependencies"]["pytest"] == "9.2.0"
    assert len(manifest["file_hashes"]) >= 5

    res = verify_trusted_runtime(rt_dir, approved_roots=(tmp_path,))
    assert res.valid is True
    assert res.classification == "TRUSTED"


def test_c1_rt_03_missing_runtime_returns_incomplete(tmp_path: Path) -> None:
    missing_dir = tmp_path / "does-not-exist"
    res = verify_trusted_runtime(missing_dir, approved_roots=(tmp_path,))
    assert res.valid is False
    assert res.classification == "INCOMPLETE"
    assert res.error_code == "RUNTIME_NOT_INSTALLED"


def test_c1_rt_04_missing_pytest_package_returns_incomplete(tmp_path: Path) -> None:
    rt_dir = _build_minimal_runtime(tmp_path, with_pytest=False)
    # Write a schema-valid manifest without pytest in dependencies
    (rt_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "runtime_id": "uniexec-python-pytest",
                "runtime_version": "1.0.0",
                "python_executable": "runtime/bin/python",
                "python_version": "3.12.3",
                "pytest_version": "9.2.0",
                "dependencies": {"pluggy": "1.7.0"},
                "integrity_algorithm": "sha256",
                "runtime_status": "trusted",
                "file_hashes": {},
            }
        ),
        encoding="utf-8",
    )
    res = verify_trusted_runtime(rt_dir, approved_roots=(tmp_path,))
    assert res.valid is False
    assert res.classification in ("INCOMPLETE", "INVALID")


def test_c1_rt_05_version_mismatch_returns_incomplete(tmp_path: Path) -> None:
    rt_dir = _build_minimal_runtime(tmp_path, with_pytest=True)
    generate_runtime_manifest(rt_dir)
    manifest_path = rt_dir / "manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["pytest_version"] = "0.0.0-mismatch"
    data["dependencies"]["pytest"] = "0.0.0-mismatch"
    manifest_path.write_text(json.dumps(data), encoding="utf-8")

    res = verify_trusted_runtime(rt_dir, approved_roots=(tmp_path,))
    assert res.valid is False
    assert res.classification == "INCOMPLETE"


def test_c1_rt_06_file_hash_tamper_returns_invalid(tmp_path: Path) -> None:
    rt_dir = _build_minimal_runtime(tmp_path, with_pytest=True)
    generate_runtime_manifest(rt_dir)
    # Tamper a tracked file after manifest signing
    site_dir = next((rt_dir / "runtime" / "lib").glob("python*/site-packages"))
    target_file = site_dir / "pytest" / "__init__.py"
    target_file.write_text("__version__ = '9.2.0'\n# TAMPERED\n", encoding="utf-8")

    res = verify_trusted_runtime(rt_dir, approved_roots=(tmp_path,))
    assert res.valid is False
    assert res.classification == "INVALID"


def test_c1_rt_07_unapproved_path_traversal_returns_invalid(tmp_path: Path) -> None:
    rt_dir = _build_minimal_runtime(tmp_path, with_pytest=True)
    generate_runtime_manifest(rt_dir)
    approved = tmp_path / "approved_only"
    approved.mkdir()
    # Path outside approved root even with traversal
    res = verify_trusted_runtime(approved / ".." / "python-pytest", approved_roots=(approved,))
    assert res.valid is False
    assert res.classification == "INVALID"


def test_c1_rt_08_symlink_escape_inside_runtime_returns_invalid(tmp_path: Path) -> None:
    rt_dir = _build_minimal_runtime(tmp_path, with_pytest=True)
    generate_runtime_manifest(rt_dir)
    outside = tmp_path / "evil_outside.py"
    outside.write_text("evil = True\n", encoding="utf-8")
    site_dir = next((rt_dir / "runtime" / "lib").glob("python*/site-packages"))
    escape_link = site_dir / "evil_link.py"
    escape_link.symlink_to(outside)

    res = verify_trusted_runtime(rt_dir, approved_roots=(tmp_path,))
    assert res.valid is False
    assert res.classification == "INVALID"


def test_c1_rt_09_isolated_mode_blocks_host_user_site() -> None:
    if not DEFAULT_PYTEST_RUNTIME_DIR.exists():
        pytest.skip("Provisioned trusted runtime not present on this host")
    py_exe = DEFAULT_PYTEST_RUNTIME_DIR / "runtime" / "bin" / "python"
    proc = subprocess.run(
        [
            str(py_exe),
            "-I",
            "-c",
            "import json, site, sys; print(json.dumps({'enable_user_site': site.ENABLE_USER_SITE, 'path': sys.path}))",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    info = json.loads(proc.stdout)
    assert info["enable_user_site"] is False
    assert not any(".local/lib" in p for p in info["path"])
    assert not any("venv314" in p for p in info["path"])


@pytest.mark.skipif(not _uniexec_live_available(), reason="Live Bubblewrap + cgroup v2 + trusted runtime required")
def test_c1_rt_10_bwrap_mounts_trusted_runtime_read_only(tmp_path: Path) -> None:
    cgroup_parent = discover_delegated_cgroup_parent()
    assert cgroup_parent is not None
    rt_res = verify_trusted_runtime(DEFAULT_PYTEST_RUNTIME_DIR)
    assert rt_res.valid

    config = LinuxSandboxConfig(
        cgroup_parent=cgroup_parent,
        python_executable=rt_res.python_executable,
        workspace_ro_dir=str(tmp_path),
        trusted_runtime_dir=rt_res.runtime_dir,
        enable_scratch_tmp=True,
        allow_unverified_for_testing=True,
        max_timeout_seconds=10.0,
    )
    backend = LinuxBubblewrapBackend(config)
    preflight = backend.preflight()
    assert preflight.ready

    probe_file = Path(rt_res.runtime_dir) / "runtime" / "tamper_attempt.txt"
    res = backend.execute(
        ExecutionRequest(
            actor_id="c1-rt-10",
            task_id="ro-check",
            source=(
                "import errno, pytest\n"
                f"p = {repr(str(probe_file))}\n"
                "try:\n"
                "    open(p, 'w').write('x')\n"
                "    print('WRITE_UNEXPECTED')\n"
                "except OSError as exc:\n"
                "    print(f'RO_DENIED:{exc.errno == errno.EROFS}:{pytest.__version__}')\n"
            ),
        )
    )
    assert res.stdout.strip() == "RO_DENIED:True:9.2.0"
