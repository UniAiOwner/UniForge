"""
Opengrep Cross-File Taint Adapter (Pure OCaml, Zero JVM).
Replaces heavy JVM-based CPG engines with fast inter-file taint analysis
via `opengrep --enable-interfile --json` (gracefully degrades when unprovisioned).
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import List, Tuple

from ..contracts.models import (
    AdapterState,
    TaintTrace,
    ToolProbeResult,
)


class OpengrepTaintAdapter:
    """Lightweight OCaml cross-file taint analyzer using Opengrep."""

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root

    def probe(self) -> ToolProbeResult:
        """Checks whether opengrep CLI is available on PATH."""
        exe = shutil.which("opengrep")
        if exe:
            return ToolProbeResult(
                tool_name="opengrep",
                state=AdapterState.AVAILABLE,
                executable_path=exe,
            )
        return ToolProbeResult(
            tool_name="opengrep",
            state=AdapterState.UNAVAILABLE,
            reason="opengrep binary not found on PATH; inter-file taint analysis skipped.",
        )

    def analyze_cross_file_taint(
        self, target_path: Path, config: str = "auto"
    ) -> Tuple[ToolProbeResult, List[TaintTrace]]:
        """Runs cross-file taint analysis using Opengrep if installed, otherwise fails closed/degrades honestly."""
        probe_res = self.probe()
        if probe_res.state != AdapterState.AVAILABLE or not probe_res.executable_path:
            return probe_res, []

        try:
            proc = subprocess.run(
                [
                    probe_res.executable_path,
                    "--config",
                    config,
                    "--enable-interfile",
                    "--json",
                    "--quiet",
                    str(target_path),
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            if proc.returncode not in (0, 1):
                return (
                    ToolProbeResult(
                        tool_name="opengrep",
                        state=AdapterState.DEGRADED,
                        executable_path=probe_res.executable_path,
                        reason=f"opengrep exited with {proc.returncode}: {proc.stderr.strip()[:200]}",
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
                        rule_id=str(res.get("check_id", "OPENGREP-TAINT")),
                        source_file=path_str,
                        source_line=line_no,
                        sink_file=path_str,
                        sink_line=line_no,
                        message=str(res.get("extra", {}).get("message", "Opengrep taint finding")),
                        engine="opengrep",
                    )
                )
            return probe_res, traces
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            return (
                ToolProbeResult(
                    tool_name="opengrep",
                    state=AdapterState.DEGRADED,
                    executable_path=probe_res.executable_path,
                    reason=f"opengrep execution failed: {exc}",
                ),
                [],
            )
