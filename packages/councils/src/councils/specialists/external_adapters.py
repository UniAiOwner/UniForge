"""
External SOTA Analyzer Adapters (ast-grep, Semgrep OSS, Gitleaks, OSV-Scanner).
Every adapter probes real binary availability and fails closed / degrades honestly
with explicit ToolProbeResult metadata (zero fake passes).
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import List, Tuple

from ..contracts.models import (
    AdapterState,
    CodeFinding,
    FindingSeverity,
    TaintTrace,
    ToolProbeResult,
)


def _is_ast_grep_binary(path: str) -> bool:
    """Verifies that a candidate binary is ast-grep and not Linux shadow 'sg' (newgrp)."""
    try:
        res = subprocess.run([path, "--version"], capture_output=True, text=True, check=False, timeout=5)
        return "ast-grep" in (res.stdout + res.stderr).lower()
    except (OSError, subprocess.SubprocessError):
        return False


def probe_external_tools() -> List[ToolProbeResult]:
    """Probes availability of ast-grep, semgrep, gitleaks, and osv-scanner."""
    probes: List[ToolProbeResult] = []

    ast_grep_bin = shutil.which("ast-grep")
    if not ast_grep_bin:
        sg_candidate = shutil.which("sg")
        if sg_candidate and _is_ast_grep_binary(sg_candidate):
            ast_grep_bin = sg_candidate

    if ast_grep_bin:
        probes.append(ToolProbeResult(tool_name="ast-grep", state=AdapterState.AVAILABLE, executable_path=ast_grep_bin))
    else:
        probes.append(ToolProbeResult(
            tool_name="ast-grep",
            state=AdapterState.UNAVAILABLE,
            reason="ast-grep binary not found on PATH; using builtin structural AST/comment-stripped fallback.",
        ))

    for tool_name, fallback_reason in [
        ("semgrep", "semgrep binary not found on PATH; intra-procedural taint adapter inactive."),
        ("gitleaks", "gitleaks binary not found on PATH; using builtin Shannon entropy + signature scanner."),
        ("osv-scanner", "osv-scanner binary not found on PATH; dependency CVE reachability check inactive."),
    ]:
        exe = shutil.which(tool_name)
        if exe:
            probes.append(ToolProbeResult(tool_name=tool_name, state=AdapterState.AVAILABLE, executable_path=exe))
        else:
            probes.append(ToolProbeResult(tool_name=tool_name, state=AdapterState.UNAVAILABLE, reason=fallback_reason))

    return probes


class ExternalAnalyzerRunner:
    """Runs available external SOTA static analyzers with strict fail-closed error boundaries."""

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root

    def run_ast_grep_pattern(
        self, pattern: str, lang: str, target_path: Path
    ) -> Tuple[ToolProbeResult, List[CodeFinding]]:
        """Executes ast-grep structural pattern search if installed."""
        exe = shutil.which("ast-grep")
        if not exe:
            sg_candidate = shutil.which("sg")
            if sg_candidate and _is_ast_grep_binary(sg_candidate):
                exe = sg_candidate

        if not exe:
            return (
                ToolProbeResult(
                    tool_name="ast-grep",
                    state=AdapterState.UNAVAILABLE,
                    reason="ast-grep not installed on system.",
                ),
                [],
            )

        try:
            proc = subprocess.run(
                [exe, "run", "--pattern", pattern, "--lang", lang, "--json", str(target_path)],
                capture_output=True,
                text=True,
                check=False,
                timeout=20,
            )
            if proc.returncode not in (0, 1):
                return (
                    ToolProbeResult(
                        tool_name="ast-grep",
                        state=AdapterState.DEGRADED,
                        executable_path=exe,
                        reason=f"ast-grep exited with {proc.returncode}: {proc.stderr.strip()[:200]}",
                    ),
                    [],
                )
            items = json.loads(proc.stdout or "[]")
            findings = [
                CodeFinding(
                    rule_id="AST-GREP-PATTERN",
                    severity=FindingSeverity.WARNING,
                    file_path=str(item.get("file", target_path)),
                    line_number=int(item.get("range", {}).get("start", {}).get("line", 0)) + 1,
                    message=f"ast-grep matched pattern '{pattern}'",
                    snippet=str(item.get("text", ""))[:120],
                    source_engine="ast-grep",
                )
                for item in items
                if isinstance(item, dict)
            ]
            return ToolProbeResult(tool_name="ast-grep", state=AdapterState.AVAILABLE, executable_path=exe), findings
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            return (
                ToolProbeResult(
                    tool_name="ast-grep",
                    state=AdapterState.DEGRADED,
                    executable_path=exe,
                    reason=f"ast-grep execution failed: {exc}",
                ),
                [],
            )

    def run_semgrep_taint(self, target_path: Path, config: str = "auto") -> Tuple[ToolProbeResult, List[TaintTrace]]:
        """Runs Semgrep OSS in JSON mode if available."""
        exe = shutil.which("semgrep")
        if not exe:
            return (
                ToolProbeResult(
                    tool_name="semgrep",
                    state=AdapterState.UNAVAILABLE,
                    reason="semgrep not installed on system.",
                ),
                [],
            )

        try:
            proc = subprocess.run(
                [exe, "--config", config, "--json", "--quiet", str(target_path)],
                capture_output=True,
                text=True,
                check=False,
                timeout=45,
            )
            if proc.returncode not in (0, 1):
                return (
                    ToolProbeResult(
                        tool_name="semgrep",
                        state=AdapterState.DEGRADED,
                        executable_path=exe,
                        reason=f"semgrep exited with {proc.returncode}: {proc.stderr.strip()[:200]}",
                    ),
                    [],
                )
            payload = json.loads(proc.stdout or "{}")
            traces: List[TaintTrace] = []
            for res in payload.get("results", []):
                if not isinstance(res, dict):
                    continue
                path_str = str(res.get("path", target_path))
                line_no = int(res.get("start", {}).get("line", 1))
                traces.append(
                    TaintTrace(
                        rule_id=str(res.get("check_id", "SEMGREP-RULE")),
                        source_file=path_str,
                        source_line=line_no,
                        sink_file=path_str,
                        sink_line=line_no,
                        message=str(res.get("extra", {}).get("message", "Semgrep finding")),
                        engine="semgrep",
                    )
                )
            return ToolProbeResult(tool_name="semgrep", state=AdapterState.AVAILABLE, executable_path=exe), traces
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            return (
                ToolProbeResult(
                    tool_name="semgrep",
                    state=AdapterState.DEGRADED,
                    executable_path=exe,
                    reason=f"semgrep execution failed: {exc}",
                ),
                [],
            )
