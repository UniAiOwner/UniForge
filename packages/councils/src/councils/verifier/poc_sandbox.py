"""
DeepAudit-style Sandbox PoC Verifier.
Executes concrete Proof-of-Concept / reproduction scripts inside UniExec Bubblewrap
to separate empirically reproducible findings from theoretical false positives.
"""

import time

from ..contracts.models import PocVerificationResult

try:
    from uniexec.runtime import build_default_compat_engine
    UNIEXEC_AVAILABLE = True
except ImportError:
    UNIEXEC_AVAILABLE = False


class SandboxPocVerifier:
    """Executes finding reproduction PoCs inside an isolated Bubblewrap sandbox."""

    def __init__(self, timeout_seconds: int = 10):
        self.timeout_seconds = timeout_seconds
        self._engine = (
            build_default_compat_engine(
                allow_unverified_for_testing=False,
                trust_mode="VERIFIED_LOCAL",
            )
            if UNIEXEC_AVAILABLE
            else None
        )

    def verify_poc(self, rule_id: str, poc_script: str) -> PocVerificationResult:
        """
        Runs a Python PoC script inside UniExec.
        Exit status == SUCCESS means the PoC reproduced/confirmed the condition.
        """
        start_t = time.perf_counter()
        if not self._engine:
            return PocVerificationResult(
                finding_rule_id=rule_id,
                reproducible=False,
                sandbox_used=False,
                exit_code=1,
                evidence="FAIL-CLOSED: UniExec Bubblewrap sandbox unavailable; PoC cannot be verified.",
                duration_ms=round((time.perf_counter() - start_t) * 1000.0, 2),
            )

        if not poc_script.strip():
            return PocVerificationResult(
                finding_rule_id=rule_id,
                reproducible=False,
                sandbox_used=False,
                exit_code=1,
                evidence="Empty PoC script rejected.",
                duration_ms=round((time.perf_counter() - start_t) * 1000.0, 2),
            )

        exec_res = self._engine.execute(script_code=poc_script, timeout_seconds=self.timeout_seconds)
        duration_ms = round((time.perf_counter() - start_t) * 1000.0, 2)
        reproducible = exec_res.status == "SUCCESS"
        evidence = (exec_res.stdout or exec_res.stderr or exec_res.error or "").strip()[:1000]
        return PocVerificationResult(
            finding_rule_id=rule_id,
            reproducible=reproducible,
            sandbox_used=True,
            exit_code=0 if reproducible else 1,
            evidence=evidence,
            duration_ms=duration_ms,
        )
