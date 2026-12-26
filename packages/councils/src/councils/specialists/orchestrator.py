"""
Unified Orchestrator for Sovereign Coding Specialists + SOTA Adapters + PoC Verifier.
Strictly maintains <= 3 cross-pillar imports (unibus, univerify, uniexec).
"""

import logging
import os
from pathlib import Path
from typing import List, Optional

from ..contracts.models import (
    CodeAuditReport,
    PocVerificationResult,
    TaintTrace,
    ToolProbeResult,
    TriadVerificationCertificate,
    UnifiedAuditReport,
)
from ..verifier.poc_sandbox import SandboxPocVerifier
from .external_adapters import ExternalAnalyzerRunner, probe_external_tools
from .kotlin_ast import KotlinSpecialist
from .python_ast import PythonSpecialist
from .security_audit import SecuritySpecialist
from .taint_opengrep import OpengrepTaintAdapter

logger = logging.getLogger(__name__)

try:
    from unibus.bus import EventPriority, UniBus
    UNIBUS_AVAILABLE = True
except ImportError:
    UNIBUS_AVAILABLE = False

try:
    from univerify.gatekeeper import Gatekeeper
    UNIVERIFY_AVAILABLE = True
except ImportError:
    UNIVERIFY_AVAILABLE = False


class SovereignTriadOrchestrator:
    """Unified Orchestration Engine for Python, Kotlin, Security, Taint & PoC Verification."""

    def __init__(self, repo_root: Optional[str] = None):
        self.repo_root = Path(repo_root or os.getcwd()).resolve()
        self.python_spec = PythonSpecialist(repo_root=str(self.repo_root))
        self.kotlin_spec = KotlinSpecialist(repo_root=str(self.repo_root))
        self.security_spec = SecuritySpecialist(repo_root=str(self.repo_root))
        self.external_runner = ExternalAnalyzerRunner(repo_root=self.repo_root)
        self.opengrep_adapter = OpengrepTaintAdapter(repo_root=self.repo_root)
        self.poc_verifier = SandboxPocVerifier()

    def audit_target(self, target_path: str, enable_deep_taint: bool = False) -> TriadVerificationCertificate:
        """Audits a single file or directory relative to repo_root."""
        resolved = (self.repo_root / target_path).resolve()
        if resolved.is_file():
            reports: List[CodeAuditReport] = []
            if resolved.suffix == ".py":
                reports.append(self.python_spec.audit_file(resolved))
            elif resolved.suffix in (".kt", ".kts"):
                reports.append(self.kotlin_spec.audit_file(resolved))
            sec_rep = self.security_spec.audit_file(resolved)
            reports.append(sec_rep)
            crit = sum(r.critical_count for r in reports)
            total = sum(len(r.findings) for r in reports)
            return TriadVerificationCertificate(
                target_path=str(resolved),
                overall_passed=(crit == 0),
                syntax_valid=True,
                security_valid=sec_rep.passed,
                invariants_valid=(crit == 0),
                artifact_soundness_score=1.0,
                details={"total_findings": total, "critical_findings": crit},
            )
        return self.verify_workspace(target_dir=str(resolved), enable_deep_taint=enable_deep_taint)

    def verify_workspace(
        self,
        target_dir: Optional[str] = None,
        enable_deep_taint: bool = False,
    ) -> TriadVerificationCertificate:
        """Runs multi-language audit across target workspace and returns TriadVerificationCertificate."""
        audit_root = Path(target_dir or self.repo_root).resolve()
        bus = UniBus() if UNIBUS_AVAILABLE else None
        lease_acquired = False

        if bus:
            success, _, _ = bus.acquire_lease(
                resource_id="council.workspace_audit_mutex",
                owner_agent="councils_orchestrator",
                ttl_seconds=30,
            )
            lease_acquired = success

        try:
            py_reports: List[CodeAuditReport] = []
            kt_reports: List[CodeAuditReport] = []
            sec_reports: List[CodeAuditReport] = []
            total_findings = 0
            critical_findings = 0

            skip_dirs = {".git", ".venv", "venv", "build", "dist", "__pycache__", ".gradle", "node_modules"}

            for root, dirs, files in os.walk(audit_root):
                dirs[:] = [d for d in dirs if d not in skip_dirs]
                for file_name in files:
                    full_path = Path(root) / file_name
                    if file_name.endswith(".py"):
                        rep = self.python_spec.audit_file(full_path)
                        py_reports.append(rep)
                        sec_rep = self.security_spec.audit_file(full_path)
                        sec_reports.append(sec_rep)
                    elif file_name.endswith((".kt", ".kts")):
                        rep = self.kotlin_spec.audit_file(full_path)
                        kt_reports.append(rep)
                        sec_rep = self.security_spec.audit_file(full_path)
                        sec_reports.append(sec_rep)
                    elif file_name == "AndroidManifest.xml":
                        sec_rep = self.security_spec.audit_file(full_path)
                        sec_reports.append(sec_rep)

            all_reports = py_reports + kt_reports + sec_reports
            for r in all_reports:
                total_findings += len(r.findings)
                critical_findings += r.critical_count

            tool_probes: List[ToolProbeResult] = probe_external_tools()
            taint_traces: List[TaintTrace] = []
            if enable_deep_taint:
                og_probe, og_traces = self.opengrep_adapter.analyze_cross_file_taint(audit_root)
                tool_probes.append(og_probe)
                taint_traces.extend(og_traces)

            syntax_ok = all(
                not any(f.rule_id in ("PY-SYNTAX-ERROR", "KT-DELIMITER-CORRUPT") for f in r.findings)
                for r in all_reports
            )
            sec_ok = all(r.passed for r in sec_reports)
            inv_ok = all(
                not any("LAW-000" in f.rule_id or "LAW-ACC-001" in f.rule_id for f in r.findings)
                for r in all_reports
            )

            artifact_score = 1.0
            if UNIVERIFY_AVAILABLE:
                target_py = next((Path(root) / f for root, _, fs in os.walk(audit_root) for f in fs if f.endswith(".py")), None)
                if target_py:
                    try:
                        code_txt = target_py.read_text(encoding="utf-8", errors="ignore")
                        gate_res = Gatekeeper().verify_code(code_text=code_txt, filename=target_py.name)
                        if gate_res.level3_artifact_score:
                            artifact_score = gate_res.level3_artifact_score.total_score
                    except (OSError, RuntimeError, ValueError) as exc:
                        logger.warning("UniVerify Gatekeeper failed on %s: %s", target_py, exc)

            overall_ok = (critical_findings == 0) and syntax_ok and sec_ok and inv_ok

            cert = TriadVerificationCertificate(
                target_path=str(audit_root),
                overall_passed=overall_ok,
                syntax_valid=syntax_ok,
                security_valid=sec_ok,
                invariants_valid=inv_ok,
                artifact_soundness_score=artifact_score,
                details={
                    "python_files_audited": len(py_reports),
                    "kotlin_files_audited": len(kt_reports),
                    "security_files_audited": len(sec_reports),
                    "total_findings": total_findings,
                    "critical_findings": critical_findings,
                    "taint_traces": len(taint_traces),
                    "tool_probes": [p.model_dump() for p in tool_probes],
                },
            )

            if bus:
                bus.publish_event(
                    topic="council.verification_completed",
                    payload={
                        "target": str(audit_root),
                        "overall_passed": overall_ok,
                        "critical_findings": critical_findings,
                    },
                    priority=EventPriority.HIGH if not overall_ok else EventPriority.NORMAL,
                )

            return cert

        finally:
            if bus and lease_acquired:
                bus.release_lease(resource_id="council.workspace_audit_mutex", owner_agent="councils_orchestrator")

    def run_unified_audit(
        self,
        target_dir: Optional[str] = None,
        poc_scripts: Optional[dict[str, str]] = None,
        enable_deep_taint: bool = False,
    ) -> UnifiedAuditReport:
        """Runs workspace audit + optional Sandbox PoC verification for critical findings."""
        audit_root = Path(target_dir or self.repo_root).resolve()
        cert = self.verify_workspace(target_dir=str(audit_root), enable_deep_taint=enable_deep_taint)
        probes = probe_external_tools()
        taint_traces: List[TaintTrace] = []
        if enable_deep_taint:
            og_probe, og_traces = self.opengrep_adapter.analyze_cross_file_taint(audit_root)
            probes.append(og_probe)
            taint_traces.extend(og_traces)

        pocs: List[PocVerificationResult] = []
        for rule_id, script in (poc_scripts or {}).items():
            pocs.append(self.poc_verifier.verify_poc(rule_id=rule_id, poc_script=script))

        return UnifiedAuditReport(
            target_path=str(audit_root),
            certificate=cert,
            taint_traces=taint_traces,
            poc_verifications=pocs,
            tool_probes=probes,
        )
