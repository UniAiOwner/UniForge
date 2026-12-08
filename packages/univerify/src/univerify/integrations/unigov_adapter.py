"""
UniGov Integration Adapter (`UVM-R6`, addresses `UVM-20`).

Provides a clean, non-circular verification bridge:
UniGov -> UniVerify -> UniExec -> EvidenceManifest -> UniVerify Decision -> UniGov
without modifying UniExec or mutating UniGov state directly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from univerify.decision.policy import VerificationPolicy
from univerify.gatekeeper import Gatekeeper
from univerify.test_runner import TestRunner


class UniGovVerificationAdapter:
    """Adapter exposing UniVerify technical verification to UniGov."""

    def __init__(self, policy: Optional[VerificationPolicy] = None):
        self.policy = policy or VerificationPolicy(require_tests=True)
        self.gatekeeper = Gatekeeper(policy=self.policy)

    def verify_task_workspace(
        self,
        *,
        task_id: str,
        workspace_root: Path,
        test_command: str,
        signing_key: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Execute isolated verification for a UniGov task without circular trust."""
        cmd_parts = test_command.strip().split()
        if not cmd_parts:
            return {
                "task_id": task_id,
                "decision_status": "INVALID",
                "passed": False,
                "exit_code": 2,
                "summary": "Empty test_command rejected by UniVerify.",
            }

        run_res = TestRunner.run_command(cmd_parts, cwd=str(workspace_root), timeout_sec=self.policy.max_test_timeout_sec)
        return {
            "task_id": task_id,
            "decision_status": run_res.status,
            "passed": run_res.passed and run_res.status == "PASS",
            "exit_code": run_res.exit_code,
            "total_tests": run_res.total_tests,
            "passed_tests": run_res.passed_tests,
            "failed_tests": run_res.failed_tests,
            "pre_workspace_digest": run_res.pre_workspace_digest,
            "post_workspace_digest": run_res.post_workspace_digest,
            "sandbox_profile": run_res.sandbox_profile,
            "summary": run_res.output_summary,
            "failures": run_res.failures,
        }

    def as_verify_fn(self, task_id: str = "unigov-task") -> Callable[[Path, str], Tuple[int, str]]:
        """
        Return a `verify_fn(ws_path, test_command) -> (exit_code, output)` compatible
        with `unigov.mcp_lifecycle.submit_evidence_and_verify` (UVM-20).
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
