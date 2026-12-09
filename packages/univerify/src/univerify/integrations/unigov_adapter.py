"""
UniGov Integration Adapter (`UVM-R6` + `UV-C3`).

Provides the authoritative, non-circular verification bridge:
UniGov -> UniGovVerificationAdapter -> UniVerify -> UniExec -> VerificationResponse -> UniGov
with artifact digest binding, idempotency, UniBus lifecycle events, and UniWatch invalidation.
"""

from __future__ import annotations

import hashlib
import shlex
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from univerify.decision.policy import DecisionStatus, VerificationPolicy
from univerify.execution.uniexec_adapter import compute_workspace_digest
from univerify.gatekeeper import Gatekeeper
from univerify.test_runner import TestRunner


class VerificationRequest(BaseModel):
    request_id: str
    artifact_id: str
    artifact_digest: str
    policy_id: str = "univerify-default-v2"
    verification_profile: str = "strict-sandbox"
    required_evidence: List[str] = Field(default_factory=lambda: ["execution_result"])
    correlation_id: str = ""
    idempotency_key: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class VerificationResponse(BaseModel):
    request_id: str
    artifact_digest: str
    verifier: str = "univerify"
    verifier_version: str = "2.0.0"
    decision: DecisionStatus
    evidence_digest: str = ""
    verification_id: str = ""
    policy_id: str = "univerify-default-v2"
    diagnostics: List[str] = Field(default_factory=list)
    provenance: Dict[str, Any] = Field(default_factory=dict)


def validate_verification_response(
    request: VerificationRequest,
    response: VerificationResponse,
) -> Tuple[bool, List[str]]:
    """Fail-closed validation binding `VerificationResponse` to `VerificationRequest`."""
    errors: List[str] = []
    if response.request_id != request.request_id:
        errors.append(
            f"REQUEST_ID_MISMATCH: expected={request.request_id}, got={response.request_id}"
        )
    if response.artifact_digest != request.artifact_digest:
        errors.append(
            f"ARTIFACT_DIGEST_MISMATCH: expected={request.artifact_digest}, got={response.artifact_digest}"
        )
    if response.verifier != "univerify":
        errors.append(f"UNTRUSTED_VERIFIER: {response.verifier}")
    if response.decision not in ("PASS", "FAIL", "INCOMPLETE", "INVALID"):
        errors.append(f"UNKNOWN_DECISION: {response.decision}")
    if response.decision == "PASS" and not response.evidence_digest:
        errors.append("MISSING_EVIDENCE_DIGEST_FOR_PASS")
    return len(errors) == 0, errors


class UniGovVerificationAdapter:
    """Adapter exposing UniVerify authoritative verification to UniGov."""

    def __init__(
        self,
        policy: Optional[VerificationPolicy] = None,
        *,
        bus_publisher: Optional[Any] = None,
        watch_adapter: Optional[Any] = None,
    ):
        self.policy = policy or VerificationPolicy(require_tests=True)
        self.gatekeeper = Gatekeeper(policy=self.policy)
        self._bus_publisher = bus_publisher
        self._watch_adapter = watch_adapter
        self._idempotency_cache: Dict[str, VerificationResponse] = {}

    def verify_request(
        self,
        request: VerificationRequest,
        *,
        workspace_root: Path,
        test_command: str,
        execution_required: bool = True,
    ) -> VerificationResponse:
        """Execute authoritative UniVerify verification bound to `VerificationRequest`."""
        ws_root = Path(workspace_root).resolve()
        if request.idempotency_key:
            cache_key = f"{request.idempotency_key}:{request.artifact_digest}"
            cached = self._idempotency_cache.get(cache_key)
            if cached is not None:
                return cached

        verification_id = f"uv-{uuid.uuid4().hex[:12]}"
        correlation_id = request.correlation_id or request.request_id
        bus_errors: List[str] = []

        if self._bus_publisher is not None:
            try:
                self._bus_publisher.publish_gate_started(
                    verification_id=verification_id,
                    correlation_id=correlation_id,
                    artifact_digest=request.artifact_digest,
                )
            except Exception as exc:
                bus_errors.append(f"UNIBUS_START_FAILED: {exc}")

        current_digest = compute_workspace_digest(ws_root)
        if request.artifact_digest and current_digest != request.artifact_digest:
            return VerificationResponse(
                request_id=request.request_id,
                artifact_digest=current_digest,
                verifier="univerify",
                decision="INVALID",
                verification_id=verification_id,
                policy_id=request.policy_id,
                diagnostics=[
                    f"ARTIFACT_DIGEST_MISMATCH: expected={request.artifact_digest}, current={current_digest}"
                ],
                provenance={
                    "artifact_id": request.artifact_id,
                    "bus_errors": bus_errors,
                    "stale_artifact": True,
                },
            )

        if not execution_required:
            ev_digest = hashlib.sha256(
                f"{verification_id}:{current_digest}:static".encode("utf-8")
            ).hexdigest()
            resp = VerificationResponse(
                request_id=request.request_id,
                artifact_digest=current_digest,
                verifier="univerify",
                decision="PASS",
                evidence_digest=ev_digest,
                verification_id=verification_id,
                policy_id=request.policy_id,
                diagnostics=[],
                provenance={
                    "artifact_id": request.artifact_id,
                    "execution_required": False,
                    "bus_errors": bus_errors,
                },
            )
            if request.idempotency_key:
                self._idempotency_cache[f"{request.idempotency_key}:{current_digest}"] = resp
            return resp

        try:
            cmd_parts = shlex.split(test_command.strip())
        except ValueError as exc:
            return VerificationResponse(
                request_id=request.request_id,
                artifact_digest=current_digest,
                verifier="univerify",
                decision="INVALID",
                verification_id=verification_id,
                policy_id=request.policy_id,
                diagnostics=[f"Malformed test_command: {exc}"],
                provenance={"artifact_id": request.artifact_id, "bus_errors": bus_errors},
            )
        if not cmd_parts:
            return VerificationResponse(
                request_id=request.request_id,
                artifact_digest=current_digest,
                verifier="univerify",
                decision="INVALID",
                verification_id=verification_id,
                policy_id=request.policy_id,
                diagnostics=["Empty test_command rejected by UniVerify."],
                provenance={"artifact_id": request.artifact_id, "bus_errors": bus_errors},
            )

        run_res = TestRunner.run_command(
            cmd_parts,
            cwd=str(ws_root),
            timeout_sec=self.policy.max_test_timeout_sec,
        )
        post_digest = run_res.post_workspace_digest or compute_workspace_digest(ws_root)
        if post_digest != current_digest:
            decision: DecisionStatus = "INVALID"
            diags = [
                f"TOCTOU_DIGEST_MISMATCH: pre={current_digest}, post={post_digest}",
                *run_res.failures,
            ]
        else:
            decision = run_res.status
            diags = list(run_res.failures)

        ev_digest = hashlib.sha256(
            f"{verification_id}:{current_digest}:{decision}:{run_res.exit_code}".encode("utf-8")
        ).hexdigest()

        if self._watch_adapter is not None and decision == "PASS":
            self._watch_adapter.record_verified(str(ws_root), current_digest)

        resp = VerificationResponse(
            request_id=request.request_id,
            artifact_digest=current_digest,
            verifier="univerify",
            decision=decision,
            evidence_digest=ev_digest,
            verification_id=verification_id,
            policy_id=request.policy_id,
            diagnostics=diags,
            provenance={
                "artifact_id": request.artifact_id,
                "exit_code": run_res.exit_code,
                "total_tests": run_res.total_tests,
                "passed_tests": run_res.passed_tests,
                "failed_tests": run_res.failed_tests,
                "pre_workspace_digest": run_res.pre_workspace_digest,
                "post_workspace_digest": post_digest,
                "execution_backend": run_res.execution_backend,
                "sandbox_profile": run_res.sandbox_profile,
                "summary": run_res.output_summary,
                "bus_errors": bus_errors,
            },
        )
        if request.idempotency_key:
            self._idempotency_cache[f"{request.idempotency_key}:{current_digest}"] = resp
        return resp

    def verify_task_workspace(
        self,
        *,
        task_id: str,
        workspace_root: Path,
        test_command: str,
        signing_key: Optional[Any] = None,
        idempotency_key: str = "",
    ) -> Dict[str, Any]:
        """Execute isolated verification for a UniGov task without circular trust."""
        ws_root = Path(workspace_root).resolve()
        ws_digest = compute_workspace_digest(ws_root)
        req = VerificationRequest(
            request_id=f"req-{task_id}-{uuid.uuid4().hex[:8]}",
            artifact_id=task_id,
            artifact_digest=ws_digest,
            correlation_id=task_id,
            idempotency_key=idempotency_key,
        )
        resp = self.verify_request(
            req,
            workspace_root=ws_root,
            test_command=test_command,
            execution_required=True,
        )
        valid_resp, val_errors = validate_verification_response(req, resp)
        if not valid_resp:
            return {
                "task_id": task_id,
                "request_id": req.request_id,
                "artifact_digest": ws_digest,
                "verifier": "univerify",
                "decision_status": "INVALID",
                "passed": False,
                "exit_code": 2,
                "summary": "; ".join(val_errors),
                "failures": val_errors,
            }

        prov = resp.provenance
        return {
            "task_id": task_id,
            "request_id": resp.request_id,
            "verification_id": resp.verification_id,
            "artifact_digest": resp.artifact_digest,
            "evidence_digest": resp.evidence_digest,
            "verifier": resp.verifier,
            "decision_status": resp.decision,
            "passed": resp.decision == "PASS",
            "exit_code": int(prov.get("exit_code", 0 if resp.decision == "PASS" else 1)),
            "total_tests": int(prov.get("total_tests", 0)),
            "passed_tests": int(prov.get("passed_tests", 0)),
            "failed_tests": int(prov.get("failed_tests", 0)),
            "pre_workspace_digest": prov.get("pre_workspace_digest", ws_digest),
            "post_workspace_digest": prov.get("post_workspace_digest", ws_digest),
            "sandbox_profile": prov.get("sandbox_profile", ""),
            "summary": prov.get("summary", resp.decision),
            "failures": resp.diagnostics,
        }

    def as_verify_fn(self, task_id: str = "unigov-task") -> Callable[[Path, str], Tuple[int, str]]:
        """
        Return a `verify_fn(ws_path, test_command) -> (exit_code, output)` compatible
        with `unigov.mcp_lifecycle.submit_evidence_and_verify` (UVM-20 / UV-C3).
        """

        def _verify(ws_path: Path, test_command: str) -> Tuple[int, str]:
            res = self.verify_task_workspace(
                task_id=task_id,
                workspace_root=ws_path,
                test_command=test_command,
            )
            code = 0 if res["passed"] else (res["exit_code"] or 1)
            return code, f"[{res['decision_status']}] {res['summary']}"

        return _verify
