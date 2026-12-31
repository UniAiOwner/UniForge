"""MCP Evidence Submission & Independent UniGov Verification."""

from __future__ import annotations

import hashlib
import shlex
import sqlite3
import sys
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from unigov.path_confinement import PathConfinementError, resolve_confined_path
from unigov.state_machine import (
    evaluate_and_unlock_dependents,
    transition_task,
)

from .mcp_lifecycle_schema import (
    MCPErrorCode,
    MCPGovernanceError,
    _audit,
    _check_idempotency,
    _store_idempotency,
    _utc_iso,
    _verify_active_claim,
)
from .mcp_lifecycle_sessions import get_validated_session


def submit_evidence_and_verify(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    task_revision: str,
    changed_files: list[str],
    test_command: str,
    workspace_root: str | Path,
    verify_fn: Callable[[Path, str], tuple[int, str]] | None = None,
    idempotency_key: str | None = None,
    use_legacy_sandbox: bool = False,
) -> dict[str, Any]:
    """Submit Antigravity completion candidate and run independent UniGov verification."""
    sess = get_validated_session(conn, session_id=session_id, agent_id=agent_id, workspace_root=workspace_root)
    req_payload = {
        "task_id": task_id,
        "task_revision": task_revision,
        "changed_files": changed_files,
        "test_command": test_command,
    }
    cached = _check_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="submit_evidence",
        agent_id=agent_id,
        request_payload=req_payload,
    )
    if cached is not None:
        return cached

    _verify_active_claim(conn, task_id=task_id, agent_id=agent_id, task_revision=task_revision)
    ws_path = Path(sess["workspace_root"])
    confined_files: list[str] = []
    for rel in changed_files:
        try:
            resolved = resolve_confined_path(rel, ws_path, allow_internal=False, require_exists=True)
            confined_files.append(str(resolved.relative_to(ws_path)))
        except PathConfinementError as exc:
            raise MCPGovernanceError(
                MCPErrorCode.INVALID_EVIDENCE,
                f"Evidence file rejected by path confinement: {exc}",
            ) from exc

    if not test_command or not test_command.strip():
        raise MCPGovernanceError(MCPErrorCode.INVALID_EVIDENCE, "test_command is required for verification")

    # Reject shell metacharacters (DEFECT-U4-01: prevent shell injection)
    for forbidden_op in (";", "&&", "||", "|", "`", "$(", ">", "<"):
        if forbidden_op in test_command:
            raise MCPGovernanceError(
                MCPErrorCode.INVALID_EVIDENCE,
                f"test_command contains disallowed shell operator '{forbidden_op}'",
            )

    try:
        argv = shlex.split(test_command.strip())
    except ValueError as exc:
        raise MCPGovernanceError(
            MCPErrorCode.INVALID_EVIDENCE,
            f"Malformed test_command: {exc}",
        ) from exc
    if not argv:
        raise MCPGovernanceError(MCPErrorCode.INVALID_EVIDENCE, "test_command resolved to empty argv")

    # Enforce authoritative verify_cmd binding (DEFECT-U4-02: prevent verify_cmd tampering)
    task_row = conn.execute("SELECT status, verify_cmd FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    auth_verify_cmd = (task_row["verify_cmd"] or "").strip() if task_row else ""
    if auth_verify_cmd and verify_fn is None:
        auth_argv = shlex.split(auth_verify_cmd)
        norm_submitted = [Path(argv[0]).name if argv[0] == sys.executable else argv[0], *argv[1:]]
        norm_auth = [Path(auth_argv[0]).name if auth_argv[0] == sys.executable else auth_argv[0], *auth_argv[1:]]
        if norm_submitted != norm_auth:
            raise MCPGovernanceError(
                MCPErrorCode.INVALID_EVIDENCE,
                "Submitted test_command does not match authoritative task verify_cmd",
            )

    if task_row and task_row["status"] in {"CLAIMED", "RUNNING", "IN_PROGRESS"}:
        if task_row["status"] == "CLAIMED":
            transition_task(
                conn,
                task_id,
                "IN_PROGRESS",
                actor=agent_id,
                reason="Preparing independent verification",
                expected_revision=task_revision,
                require_evidence=False,
            )
        transition_task(
            conn,
            task_id,
            "VERIFYING",
            actor="unigov-verifier",
            reason="Independent UniGov verification started",
            expected_revision=task_revision,
            require_evidence=False,
        )

    # Authoritative UniVerify default verification path (zero silent legacy fallback)
    if verify_fn is not None:
        exit_code, output_text = verify_fn(ws_path, test_command)
        sandbox_status = "VERIFICATION_PASSED" if exit_code == 0 else "VERIFICATION_FAILED"
    elif not use_legacy_sandbox:
        from unigov.executor import SandboxUnavailableError, _run_verify_with_univerify

        try:
            sb_res = _run_verify_with_univerify(
                task_id=task_id,
                work_root=ws_path,
                exec_cmd=test_command,
                classification="UNIVERIFY",
            )
        except SandboxUnavailableError as exc:
            run_id = f"vrun_{uuid.uuid4().hex[:14]}"
            now_iso = _utc_iso()
            with conn:
                conn.execute(
                    """
                    INSERT INTO verification_runs (
                        run_id, task_id, task_revision, command_executed, exit_code, status,
                        passed, output_snippet, started_at, finished_at
                    ) VALUES (?, ?, ?, ?, ?, 'SANDBOX_UNAVAILABLE', 0, ?, ?, ?)
                    """,
                    (run_id, task_id, task_revision, test_command, -1, str(exc)[:4000], now_iso, now_iso),
                )
            raise MCPGovernanceError(
                MCPErrorCode.VERIFICATION_REJECTED,
                f"UniVerify/UniExec sandbox unavailable (fail-closed, no host fallback, no legacy fallback): {exc}",
            ) from exc
        exit_code = int(sb_res["exit_code"])
        output_text = (sb_res["stderr"] + "\n" + sb_res["stdout"]).strip()
        if sb_res.get("failure_category") == "UNIVERIFY_INCOMPLETE" and "unavailable" in output_text.lower():
            raise MCPGovernanceError(
                MCPErrorCode.VERIFICATION_REJECTED,
                f"UniVerify/UniExec sandbox unavailable (no host fallback): {output_text}",
            )
        sandbox_status = "VERIFICATION_PASSED" if exit_code == 0 else "VERIFICATION_FAILED"
    else:
        from unigov.executor import SandboxUnavailableError, _run_verify_in_sandbox

        try:
            sb_res = _run_verify_in_sandbox(
                argv=argv,
                work_root=ws_path,
                task_id=task_id,
                timeout_seconds=30.0,
            )
            exit_code = int(sb_res["exit_code"])
            output_text = (sb_res.get("stdout") or "") + (sb_res.get("stderr") or "")
            sandbox_status = "VERIFICATION_PASSED" if exit_code == 0 else "VERIFICATION_FAILED"
        except SandboxUnavailableError as exc:
            run_id = f"vrun_{uuid.uuid4().hex[:14]}"
            now_iso = _utc_iso()
            with conn:
                conn.execute(
                    """
                    INSERT INTO verification_runs (
                        run_id, task_id, task_revision, command_executed, exit_code, status,
                        passed, output_snippet, started_at, finished_at
                    ) VALUES (?, ?, ?, ?, ?, 'SANDBOX_UNAVAILABLE', 0, ?, ?, ?)
                    """,
                    (run_id, task_id, task_revision, test_command, -1, str(exc)[:1000], now_iso, now_iso),
                )
            _audit(
                conn,
                task_id=task_id,
                check_type="MCP_INDEPENDENT_VERIFICATION",
                passed=False,
                details={"run_id": run_id, "agent_id": agent_id, "error": "SANDBOX_UNAVAILABLE"},
            )
            raise MCPGovernanceError(
                MCPErrorCode.VERIFICATION_REJECTED,
                f"UniExec sandbox unavailable (fail-closed, no host fallback): {exc}",
            ) from exc

    passed = exit_code == 0
    run_id = f"vrun_{uuid.uuid4().hex[:14]}"
    digest = hashlib.sha256(output_text.encode("utf-8", errors="replace")).hexdigest()
    now_iso = _utc_iso()
    with conn:
        conn.execute(
            """
            INSERT INTO verification_runs (
                run_id, task_id, task_revision, command_executed, exit_code, status,
                passed, output_sha256, output_snippet, started_at, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                task_id,
                task_revision,
                test_command,
                exit_code,
                sandbox_status,
                1 if passed else 0,
                digest,
                output_text[:1000],
                now_iso,
                now_iso,
            ),
        )

    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_INDEPENDENT_VERIFICATION",
        passed=passed,
        details={
            "run_id": run_id,
            "agent_id": agent_id,
            "task_revision": task_revision,
            "changed_files": confined_files,
            "exit_code": exit_code,
        },
    )

    if not passed:
        with conn:
            conn.execute(
                """
                INSERT INTO mcp_execution_records (
                    record_id, task_id, task_revision, agent_id, session_id,
                    stage, progress_pct, progress_message, correlation_id, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'FAILED', 90, 'Independent verification failed', ?, ?)
                """,
                (f"rec_{uuid.uuid4().hex[:12]}", task_id, task_revision, agent_id, session_id, str(uuid.uuid4()), _utc_iso()),
            )
        raise MCPGovernanceError(
            MCPErrorCode.VERIFICATION_REJECTED,
            f"Independent UniGov verification failed (exit_code={exit_code}, run_id={run_id})",
        )

    transition_res = transition_task(
        conn,
        task_id,
        "COMPLETED",
        actor="unigov-verifier",
        reason=f"Verified by UniGov run {run_id}",
        expected_revision=task_revision,
        evidence_run_id=run_id,
        require_evidence=True,
    )
    unlocked = evaluate_and_unlock_dependents(conn, task_id)
    from .next_task_advisor import recommend_next_task

    next_rec = recommend_next_task(
        conn,
        completed_task_id=task_id,
        workspace_root=ws_path,
        unlocked_dependents=unlocked,
    )
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_execution_records (
                record_id, task_id, task_revision, agent_id, session_id,
                stage, progress_pct, progress_message, correlation_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'COMPLETED', 100, 'Verified and completed', ?, ?)
            """,
            (f"rec_{uuid.uuid4().hex[:12]}", task_id, task_revision, agent_id, session_id, str(uuid.uuid4()), _utc_iso()),
        )
    response = {
        "ok": True,
        "task_id": task_id,
        "task_status": transition_res["to_status"],
        "verification_run_id": run_id,
        "passed": True,
        "changed_files": confined_files,
        "unlocked_dependents": unlocked,
        "next_task_recommendation": next_rec,
    }
    _store_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="submit_evidence",
        agent_id=agent_id,
        task_id=task_id,
        request_payload=req_payload,
        response=response,
    )
    return response


