"""WS-15: P5 JSON and Markdown Verification Report Formatters."""

from __future__ import annotations

import json

from ui_designer.verification.models import P5VerificationReport


def format_p5_json(report: P5VerificationReport) -> str:
    """Deterministic JSON representation of P5VerificationReport."""
    return json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def format_p5_markdown(report: P5VerificationReport) -> str:
    """Developer-readable Markdown summary for P5 verification."""
    lines = [
        "# UniUiDesigner P5 Visual QA & Runtime Verification",
        "",
        f"- **Run ID:** `{report.run_id}`",
        f"- **Contract:** `{report.contract_id}`",
        f"- **Overall Runtime Status:** `{report.overall_runtime_status.value}`",
        f"- **Build Gate:** `{report.build_gate.status.value}` — {report.build_gate.details}",
        f"- **Ready Devices:** {len(report.environment.ready_device_serials)}",
        f"- **Screenshots Captured:** {len(report.screenshots)}",
        f"- **Visual Comparisons:** {len(report.visual_comparisons)}",
        "",
        "## L01–L14 Static vs Runtime Evidence",
        "| Layer | Static | Runtime | Visual | Accessibility | Performance |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for le in report.layer_evidence:
        lines.append(
            f"| {le.layer_id.value} | {le.static_status.value} | {le.runtime_status.value} | "
            f"{le.visual_status.value} | {le.accessibility_status.value} | {le.performance_status.value} |"
        )
    lines.extend(["", "## Privacy & Permission Findings"])
    if not report.privacy_findings:
        lines.append("None.")
    else:
        for pf in report.privacy_findings:
            lines.append(f"- **{pf['check']}** (static=`{pf['static_status']}`, runtime=`{pf['runtime_status']}`): {pf['detail']}")
    lines.extend(["", "## Limitations"])
    lines.extend(f"- {lim}" for lim in report.limitations)
    lines.append("")
    return "\n".join(lines)
