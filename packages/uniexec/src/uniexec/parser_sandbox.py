"""
UV-C2: Isolated Bubblewrap Runner for Trusted Language Parser Runtimes
(`uniexec-kotlin-psi` and `uniexec-typescript-ast`).
"""

from __future__ import annotations

import json
import math
import resource
import shutil
import subprocess
from pathlib import Path
from typing import Any

from uniexec.trusted_runtime import verify_trusted_parser_runtime

MAX_PARSER_INPUT_BYTES = 2 * 1024 * 1024
MAX_PARSER_OUTPUT_BYTES = 1024 * 1024


def run_isolated_parser(
    *,
    runtime_id: str,
    runtime_dir: Path | str,
    command_args: list[str],
    source_bytes: bytes,
    expected_request_id: str,
    expected_digest: str,
    timeout_sec: float = 15.0,
    max_output_bytes: int = MAX_PARSER_OUTPUT_BYTES,
    extra_ro_binds: tuple[Path, ...] = (),
) -> dict[str, Any]:
    """
    Execute a verified trusted parser runtime inside Bubblewrap with:
    - pre-exec SHA-256 runtime manifest verification
    - `--unshare-all` (network disabled)
    - `--ro-bind` immutable runtime
    - `--clearenv` minimal environment
    - bounded input, bounded output, CPU/fsize/nofile rlimits, and timeout
    - zero host fallback
    """
    if len(source_bytes) > MAX_PARSER_INPUT_BYTES:
        return {
            "status": "INVALID_RESULT",
            "classification": "INVALID",
            "errors": [f"Source exceeds max bounded size of {MAX_PARSER_INPUT_BYTES} bytes."],
        }

    rt_res = verify_trusted_parser_runtime(runtime_dir, expected_runtime_id=runtime_id)
    if not rt_res.valid:
        mapped_status = "INVALID_RESULT" if rt_res.classification == "INVALID" else "UNAVAILABLE"
        return {
            "status": mapped_status,
            "classification": rt_res.classification,
            "error_code": rt_res.error_code,
            "errors": [f"{rt_res.error_code}: {rt_res.reason}"],
        }

    bwrap = shutil.which("bwrap")
    if not bwrap:
        return {
            "status": "UNAVAILABLE",
            "classification": "INCOMPLETE",
            "error_code": "BWRAP_UNAVAILABLE",
            "errors": ["Bubblewrap (bwrap) unavailable; host parser fallback is forbidden."],
        }

    cmd: list[str] = [
        bwrap,
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--setenv", "PATH", "/usr/bin:/bin",
        "--setenv", "HOME", "/tmp",
        "--setenv", "LANG", "C.UTF-8",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind", "/lib64", "/lib64",
        "--ro-bind-try", "/etc/java-21-openjdk", "/etc/java-21-openjdk",
        "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
        "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
        "--ro-bind", rt_res.runtime_dir, rt_res.runtime_dir,
    ]
    for bind_path in extra_ro_binds:
        resolved = bind_path.resolve()
        if resolved.exists():
            cmd.extend(["--ro-bind", str(resolved), str(resolved)])

    cmd.extend(["--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc"])
    cmd.extend(command_args)

    cpu_secs = max(1, math.ceil(timeout_sec))

    def _apply_rlimits() -> None:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_secs, cpu_secs))
        resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024 * 1024, 10 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))

    try:
        proc = subprocess.run(
            cmd,
            input=source_bytes,
            capture_output=True,
            timeout=timeout_sec,
            preexec_fn=_apply_rlimits,
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "TIMEOUT",
            "classification": "INCOMPLETE",
            "error_code": "PARSER_TIMEOUT",
            "errors": [f"Isolated parser timed out after {timeout_sec}s."],
        }
    except OSError as exc:
        return {
            "status": "CRASHED",
            "classification": "INCOMPLETE",
            "error_code": "PARSER_LAUNCH_FAILED",
            "errors": [f"Failed launching isolated parser: {exc}"],
        }

    if len(proc.stdout) > max_output_bytes:
        return {
            "status": "INVALID_RESULT",
            "classification": "INVALID",
            "error_code": "OVERSIZED_PARSER_OUTPUT",
            "errors": [f"Parser stdout ({len(proc.stdout)} bytes) exceeded {max_output_bytes} bytes."],
        }

    stdout_text = proc.stdout.decode("utf-8", errors="replace").strip()
    if not stdout_text:
        stderr_text = proc.stderr.decode("utf-8", errors="replace").strip()
        return {
            "status": "CRASHED",
            "classification": "INCOMPLETE",
            "error_code": "PARSER_EMPTY_OUTPUT",
            "errors": [f"Parser exited ({proc.returncode}) with empty stdout: {stderr_text[:300]}"],
        }

    try:
        payload = json.loads(stdout_text)
    except json.JSONDecodeError as exc:
        return {
            "status": "INVALID_RESULT",
            "classification": "INVALID",
            "error_code": "MALFORMED_PARSER_JSON",
            "errors": [f"Parser emitted invalid JSON: {exc}"],
        }

    if not isinstance(payload, dict):
        return {
            "status": "INVALID_RESULT",
            "classification": "INVALID",
            "error_code": "INVALID_PARSER_SCHEMA",
            "errors": ["Parser JSON root must be an object."],
        }

    if payload.get("request_id") != expected_request_id:
        return {
            "status": "INVALID_RESULT",
            "classification": "INVALID",
            "error_code": "REQUEST_ID_MISMATCH",
            "errors": ["Parser response request_id does not match request."],
        }

    if payload.get("source_digest") != expected_digest:
        return {
            "status": "INVALID_RESULT",
            "classification": "INVALID",
            "error_code": "SOURCE_DIGEST_MISMATCH",
            "errors": [
                f"Source digest mismatch: expected={expected_digest}, got={payload.get('source_digest')}"
            ],
        }

    payload.setdefault("runtime_sha256", rt_res.manifest_sha256)
    return payload
