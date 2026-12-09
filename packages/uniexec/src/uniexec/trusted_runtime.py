"""
UV-C1.3: Trusted Python + Pytest Runtime Manifest & Integrity Verifier.

Provides deterministic manifest generation and pre-execution integrity
verification for immutable read-only Bubblewrap test runtimes.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_TRUSTED_RUNTIME_ROOT = Path.home() / ".local" / "share" / "uniexec" / "runtimes"
DEFAULT_PYTEST_RUNTIME_DIR = DEFAULT_TRUSTED_RUNTIME_ROOT / "python-pytest"
DEFAULT_KOTLIN_PSI_RUNTIME_DIR = DEFAULT_TRUSTED_RUNTIME_ROOT / "kotlin-psi"
DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR = DEFAULT_TRUSTED_RUNTIME_ROOT / "typescript-ast"
APPROVED_RUNTIME_ROOTS: tuple[Path, ...] = (
    DEFAULT_TRUSTED_RUNTIME_ROOT,
    Path("/opt/uniexec/runtimes"),
)
REQUIRED_PACKAGES: tuple[str, ...] = ("pytest", "pluggy", "iniconfig", "packaging", "pygments")


@dataclass(frozen=True, slots=True)
class RuntimeVerificationResult:
    valid: bool
    classification: str  # TRUSTED | INCOMPLETE | INVALID
    runtime_id: str = ""
    runtime_version: str = ""
    python_version: str = ""
    pytest_version: str = ""
    python_executable: str = ""
    runtime_dir: str = ""
    manifest_sha256: str = ""
    error_code: str = ""
    reason: str = ""
    manifest: dict[str, Any] | None = None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _collect_runtime_file_hashes(runtime_dir: Path) -> dict[str, str]:
    rt_root = runtime_dir / "runtime"
    hashes: dict[str, str] = {}
    lock_file = runtime_dir / "requirements.lock"
    if lock_file.is_file() and not lock_file.is_symlink():
        hashes["requirements.lock"] = _sha256_file(lock_file)

    for dirpath, dirnames, filenames in os.walk(rt_root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for fname in sorted(filenames):
            if fname.endswith((".pyc", ".pyo")):
                continue
            fpath = Path(dirpath) / fname
            if fpath.is_symlink():
                continue
            if fpath.is_file():
                rel = fpath.relative_to(runtime_dir).as_posix()
                hashes[rel] = _sha256_file(fpath)
    return hashes


def generate_runtime_manifest(
    runtime_dir: Path | str,
    *,
    runtime_id: str = "uniexec-python-pytest",
    runtime_version: str = "1.0.0",
) -> dict[str, Any]:
    """Inspect a provisioned runtime directory and write signed-style SHA-256 `manifest.json`."""
    rt_dir = Path(runtime_dir).resolve()
    py_exe = rt_dir / "runtime" / "bin" / "python"
    if not py_exe.exists():
        raise FileNotFoundError(f"Runtime Python interpreter missing: {py_exe}")

    probe = subprocess.run(
        [
            str(py_exe),
            "-I",
            "-c",
            (
                "import importlib.metadata as m, json, sys; "
                f"pkgs = {list(REQUIRED_PACKAGES)!r}; "
                "vers = {p: m.version(p) for p in pkgs}; "
                "print(json.dumps({'python_version': sys.version.split()[0], 'packages': vers}))"
            ),
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    info = json.loads(probe.stdout)
    file_hashes = _collect_runtime_file_hashes(rt_dir)
    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "runtime_id": runtime_id,
        "runtime_version": runtime_version,
        "python_executable": "runtime/bin/python",
        "python_version": info["python_version"],
        "pytest_version": info["packages"]["pytest"],
        "dependencies": info["packages"],
        "dependency_lock": "requirements.lock",
        "integrity_algorithm": "sha256",
        "runtime_status": "trusted",
        "file_count": len(file_hashes),
        "file_hashes": file_hashes,
    }
    manifest_path = rt_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify_trusted_runtime(
    runtime_dir: Path | str,
    *,
    expected_runtime_id: str = "uniexec-python-pytest",
    approved_roots: tuple[Path, ...] | None = None,
) -> RuntimeVerificationResult:
    """
    Fail-closed verification of a trusted UniExec Python + Pytest runtime.
    Distinguishes missing/incomplete (`INCOMPLETE`) from tampering/escapes (`INVALID`).
    """
    raw_path = Path(runtime_dir)
    if ".." in raw_path.parts:
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(raw_path),
            error_code="RUNTIME_PATH_TRAVERSAL",
            reason="Runtime path must not contain '..' traversal.",
        )
    if raw_path.is_symlink():
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(raw_path),
            error_code="SYMLINK_ESCAPE_DETECTED",
            reason=f"Runtime root must not be a symlink: {raw_path}",
        )

    rt_dir = raw_path.resolve()
    roots = tuple(r.resolve() for r in (approved_roots or APPROVED_RUNTIME_ROOTS))
    if not any(rt_dir == r or r in rt_dir.parents for r in roots):
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="RUNTIME_PATH_UNTRUSTED",
            reason=f"Runtime path '{rt_dir}' is outside approved trusted roots.",
        )

    if not rt_dir.is_dir():
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_dir=str(rt_dir),
            error_code="RUNTIME_NOT_INSTALLED",
            reason=f"Trusted runtime directory does not exist: {rt_dir}",
        )

    manifest_path = rt_dir / "manifest.json"
    if manifest_path.is_symlink():
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="SYMLINK_ESCAPE_DETECTED",
            reason="manifest.json must not be a symlink.",
        )
    if not manifest_path.is_file():
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_dir=str(rt_dir),
            error_code="MANIFEST_MISSING",
            reason=f"Runtime manifest missing: {manifest_path}",
        )

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="MANIFEST_MALFORMED",
            reason=f"Failed parsing runtime manifest: {exc}",
        )

    required_keys = {
        "schema_version",
        "runtime_id",
        "runtime_version",
        "python_executable",
        "python_version",
        "pytest_version",
        "dependencies",
        "integrity_algorithm",
        "runtime_status",
        "file_hashes",
    }
    if (
        not isinstance(manifest, dict)
        or not required_keys.issubset(manifest.keys())
        or manifest.get("integrity_algorithm") != "sha256"
        or not isinstance(manifest.get("file_hashes"), dict)
        or not isinstance(manifest.get("dependencies"), dict)
    ):
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="MANIFEST_MALFORMED",
            reason="Runtime manifest schema validation failed.",
        )

    if manifest["runtime_id"] != expected_runtime_id or manifest["runtime_status"] != "trusted":
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_id=str(manifest.get("runtime_id", "")),
            runtime_dir=str(rt_dir),
            error_code="RUNTIME_IDENTITY_MISMATCH",
            reason="Unexpected runtime_id or non-trusted runtime_status.",
        )

    # Check all symlinks inside runtime/ stay strictly within rt_dir or /usr (for base python binary)
    rt_sub = rt_dir / "runtime"
    for dirpath, _dirnames, filenames in os.walk(rt_sub, followlinks=False):
        for name in filenames:
            p = Path(dirpath) / name
            if p.is_symlink():
                try:
                    resolved_tgt = p.resolve(strict=True)
                except OSError:
                    return RuntimeVerificationResult(
                        valid=False,
                        classification="INVALID",
                        runtime_dir=str(rt_dir),
                        error_code="SYMLINK_ESCAPE_DETECTED",
                        reason=f"Broken symlink in runtime: {p}",
                    )
                in_rt = resolved_tgt == rt_dir or rt_dir in resolved_tgt.parents
                in_usr = Path("/usr") in resolved_tgt.parents
                if not (in_rt or (p.parent.name == "bin" and in_usr)):
                    return RuntimeVerificationResult(
                        valid=False,
                        classification="INVALID",
                        runtime_dir=str(rt_dir),
                        error_code="SYMLINK_ESCAPE_DETECTED",
                        reason=f"Symlink '{p}' escapes trusted runtime to '{resolved_tgt}'.",
                    )

    py_rel = str(manifest["python_executable"])
    py_exe = rt_dir / py_rel
    if not py_exe.exists() or rt_dir not in py_exe.parent.resolve().parents:
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_id=str(manifest["runtime_id"]),
            runtime_version=str(manifest["runtime_version"]),
            runtime_dir=str(rt_dir),
            error_code="PYTHON_INTERPRETER_MISSING",
            reason=f"Runtime python interpreter missing: {py_exe}",
        )

    # Verify site-packages/pytest exists before full hash audit
    sp_dirs = list((rt_dir / "runtime" / "lib").glob("python*/site-packages"))
    if not sp_dirs or not (sp_dirs[0] / "pytest").is_dir():
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_id=str(manifest["runtime_id"]),
            runtime_version=str(manifest["runtime_version"]),
            runtime_dir=str(rt_dir),
            error_code="PYTEST_UNAVAILABLE",
            reason="pytest package missing from trusted runtime site-packages.",
        )

    # Verify recorded SHA-256 hashes & reject unexpected unhashed site-packages files
    recorded_hashes: dict[str, str] = manifest["file_hashes"]
    live_hashes = _collect_runtime_file_hashes(rt_dir)
    if set(recorded_hashes.keys()) != set(live_hashes.keys()):
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_id=str(manifest["runtime_id"]),
            runtime_version=str(manifest["runtime_version"]),
            runtime_dir=str(rt_dir),
            error_code="RUNTIME_HASH_MISMATCH",
            reason="Runtime file inventory differs from manifest file_hashes.",
        )
    for rel, expected_digest in recorded_hashes.items():
        if live_hashes.get(rel) != expected_digest:
            return RuntimeVerificationResult(
                valid=False,
                classification="INVALID",
                runtime_id=str(manifest["runtime_id"]),
                runtime_version=str(manifest["runtime_version"]),
                runtime_dir=str(rt_dir),
                error_code="RUNTIME_HASH_MISMATCH",
                reason=f"SHA-256 mismatch on '{rel}'.",
            )

    # Verify live interpreter & pytest versions match manifest under -I isolated mode
    try:
        probe = subprocess.run(
            [
                str(py_exe),
                "-I",
                "-c",
                (
                    "import importlib.metadata as m, json, sys; "
                    "print(json.dumps({'py': sys.version.split()[0], 'pytest': m.version('pytest')}))"
                ),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        live_ver = json.loads(probe.stdout)
    except Exception as exc:
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_id=str(manifest["runtime_id"]),
            runtime_version=str(manifest["runtime_version"]),
            runtime_dir=str(rt_dir),
            error_code="PYTEST_UNAVAILABLE",
            reason=f"Failed probing runtime interpreter/pytest: {exc}",
        )

    if live_ver["py"] != manifest["python_version"] or live_ver["pytest"] != manifest["pytest_version"]:
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_id=str(manifest["runtime_id"]),
            runtime_version=str(manifest["runtime_version"]),
            python_version=live_ver["py"],
            pytest_version=live_ver["pytest"],
            runtime_dir=str(rt_dir),
            error_code="VERSION_MISMATCH",
            reason=f"Expected py={manifest['python_version']}/pytest={manifest['pytest_version']}, got {live_ver}.",
        )

    return RuntimeVerificationResult(
        valid=True,
        classification="TRUSTED",
        runtime_id=str(manifest["runtime_id"]),
        runtime_version=str(manifest["runtime_version"]),
        python_version=str(manifest["python_version"]),
        pytest_version=str(manifest["pytest_version"]),
        python_executable=str(py_exe),
        runtime_dir=str(rt_dir),
        manifest_sha256=_sha256_file(manifest_path),
        manifest=manifest,
    )


def verify_trusted_parser_runtime(
    runtime_dir: Path | str,
    *,
    expected_runtime_id: str,
    approved_roots: tuple[Path, ...] | None = None,
) -> RuntimeVerificationResult:
    """
    Fail-closed SHA-256 verification for trusted language-parser runtimes
    (`uniexec-kotlin-psi`, `uniexec-typescript-ast`).
    """
    raw_path = Path(runtime_dir)
    if ".." in raw_path.parts:
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(raw_path),
            error_code="RUNTIME_PATH_TRAVERSAL",
            reason="Runtime path must not contain '..' traversal.",
        )
    if raw_path.is_symlink():
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(raw_path),
            error_code="SYMLINK_ESCAPE_DETECTED",
            reason=f"Runtime root must not be a symlink: {raw_path}",
        )

    rt_dir = raw_path.resolve()
    roots = tuple(r.resolve() for r in (approved_roots or APPROVED_RUNTIME_ROOTS))
    if not any(rt_dir == r or r in rt_dir.parents for r in roots):
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="RUNTIME_PATH_UNTRUSTED",
            reason=f"Runtime path '{rt_dir}' is outside approved trusted roots.",
        )

    if not rt_dir.is_dir():
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_dir=str(rt_dir),
            error_code="RUNTIME_NOT_INSTALLED",
            reason=f"Trusted parser runtime directory does not exist: {rt_dir}",
        )

    manifest_path = rt_dir / "manifest.json"
    if manifest_path.is_symlink():
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="SYMLINK_ESCAPE_DETECTED",
            reason="manifest.json must not be a symlink.",
        )
    if not manifest_path.is_file():
        return RuntimeVerificationResult(
            valid=False,
            classification="INCOMPLETE",
            runtime_dir=str(rt_dir),
            error_code="MANIFEST_MISSING",
            reason=f"Runtime manifest missing: {manifest_path}",
        )

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="MANIFEST_MALFORMED",
            reason=f"Failed parsing parser runtime manifest: {exc}",
        )

    required_keys = {
        "schema_version",
        "runtime_id",
        "runtime_version",
        "parser_id",
        "parser_version",
        "integrity_algorithm",
        "runtime_status",
        "file_hashes",
    }
    if (
        not isinstance(manifest, dict)
        or not required_keys.issubset(manifest.keys())
        or manifest.get("integrity_algorithm") != "sha256"
        or not isinstance(manifest.get("file_hashes"), dict)
    ):
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_dir=str(rt_dir),
            error_code="MANIFEST_MALFORMED",
            reason="Parser runtime manifest schema validation failed.",
        )

    if manifest["runtime_id"] != expected_runtime_id or manifest["runtime_status"] != "trusted":
        return RuntimeVerificationResult(
            valid=False,
            classification="INVALID",
            runtime_id=str(manifest.get("runtime_id", "")),
            runtime_dir=str(rt_dir),
            error_code="RUNTIME_IDENTITY_MISMATCH",
            reason="Unexpected runtime_id or non-trusted runtime_status.",
        )

    file_hashes: dict[str, str] = manifest["file_hashes"]
    for dirpath, _dirnames, filenames in os.walk(rt_dir, followlinks=False):
        for name in filenames:
            p = Path(dirpath) / name
            if p == manifest_path:
                continue
            if p.is_symlink():
                return RuntimeVerificationResult(
                    valid=False,
                    classification="INVALID",
                    runtime_id=str(manifest["runtime_id"]),
                    runtime_dir=str(rt_dir),
                    error_code="SYMLINK_ESCAPE_DETECTED",
                    reason=f"Symlink not permitted inside parser runtime: {p}",
                )
            rel = p.relative_to(rt_dir).as_posix()
            if rel not in file_hashes:
                return RuntimeVerificationResult(
                    valid=False,
                    classification="INVALID",
                    runtime_id=str(manifest["runtime_id"]),
                    runtime_dir=str(rt_dir),
                    error_code="UNTRACKED_RUNTIME_FILE",
                    reason=f"Untracked file detected in parser runtime: {rel}",
                )

    for rel, expected_sha in file_hashes.items():
        if ".." in Path(rel).parts or Path(rel).is_absolute():
            return RuntimeVerificationResult(
                valid=False,
                classification="INVALID",
                runtime_id=str(manifest["runtime_id"]),
                runtime_dir=str(rt_dir),
                error_code="RUNTIME_PATH_TRAVERSAL",
                reason=f"Invalid relative path in manifest: {rel}",
            )
        fpath = rt_dir / rel
        if not fpath.is_file():
            return RuntimeVerificationResult(
                valid=False,
                classification="INVALID",
                runtime_id=str(manifest["runtime_id"]),
                runtime_dir=str(rt_dir),
                error_code="RUNTIME_FILE_MISSING",
                reason=f"Tracked parser runtime file missing: {rel}",
            )
        actual_sha = _sha256_file(fpath)
        if actual_sha != expected_sha:
            return RuntimeVerificationResult(
                valid=False,
                classification="INVALID",
                runtime_id=str(manifest["runtime_id"]),
                runtime_dir=str(rt_dir),
                error_code="RUNTIME_HASH_MISMATCH",
                reason=f"SHA-256 mismatch for '{rel}'",
            )

    return RuntimeVerificationResult(
        valid=True,
        classification="TRUSTED",
        runtime_id=str(manifest["runtime_id"]),
        runtime_version=str(manifest["runtime_version"]),
        runtime_dir=str(rt_dir),
        manifest_sha256=_sha256_file(manifest_path),
        manifest=manifest,
    )
