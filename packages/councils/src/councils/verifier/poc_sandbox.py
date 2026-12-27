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

    def __init__(self, timeout_seconds: int = 10, *, state_dir: str | None = None):
        self.timeout_seconds = timeout_seconds
        self._init_error: str | None = None
        self._engine = None
        if UNIEXEC_AVAILABLE:
            try:
                self._engine = build_default_compat_engine(
                    state_dir=state_dir,
                    allow_unverified_for_testing=False,
                    trust_mode="VERIFIED_LOCAL",
                )
            except Exception as exc:
                self._init_error = str(exc)

    def close(self) -> None:
        if self._engine is not None and hasattr(self._engine, "close"):
            self._engine.close()

    def verify_poc(self, rule_id: str, poc_script: str) -> PocVerificationResult:
        """
        Runs a Python PoC script inside UniExec.
        Exit status == SUCCESS means the PoC reproduced/confirmed the condition.
        """
        start_t = time.perf_counter()
        if not self._engine:
            reason = (
                f"FAIL-CLOSED: UniExec Bubblewrap sandbox unavailable ({self._init_error})."
                if self._init_error
                else "FAIL-CLOSED: UniExec Bubblewrap sandbox unavailable; PoC cannot be verified."
            )
            return PocVerificationResult(
                finding_rule_id=rule_id,
                reproducible=False,
                sandbox_used=False,
                exit_code=1,
                evidence=reason,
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
