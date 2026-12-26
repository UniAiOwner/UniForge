"""Deterministic JSON and Markdown report formatters for 14-layer audits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from ui_designer.core.models import AuditReport, AuditSeverity, LayerFinding


def format_audit_json(report: AuditReport) -> str:
    """Render an AuditReport as deterministic, schema-valid JSON."""
    payload = report.model_dump(mode="json")
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _render_findings_section(findings: List[LayerFinding], severity: AuditSeverity) -> List[str]:
    matched = [f for f in findings if f.severity == severity]
    if not matched:
        return ["None."]
    lines: List[str] = []
    for f in matched:
        loc = f"{f.file_path}:{f.line}" if f.line is not None else f.file_path
        lines.append(f"- **[{f.rule_id}]** ({f.layer_id.value}) `{loc}` — {f.evidence}")
    return lines


def format_audit_markdown(report: AuditReport) -> str:
    """Render an AuditReport as a structured developer-facing Markdown report."""
    all_findings = [f for layer in report.layers for f in layer.findings]
    lines: List[str] = [
        "# UniUiDesigner 14-Layer Audit",
        "",
        "## Executive Summary",
        f"- **Overall Status:** `{report.overall_status.value}`",
        f"- **Static Overall Status:** `{report.static_overall_status.value}`",
        f"- **Runtime Overall Status:** `{report.runtime_overall_status.value}`",
        f"- **Findings:** {report.summary.total_findings} total "
        f"(Applicable: {report.summary.applicable_layers}, NOT_APPLICABLE: {report.summary.not_applicable_layers})",
        "",
        "## Contract Information",
        f"- **Contract ID:** `{report.contract_id}`",
        f"- **Contract Version:** `{report.contract_version}`",
        "",
        "## Target Information",
        f"- **Target:** `{report.target_path}`",
        f"- **Supported Files Inspected:** {len(report.discovery.supported_files)}",
        f"- **Source Tree Hash:** `{report.discovery.source_tree_hash}`",
        "",
        "## Overall Status",
        f"`{report.overall_status.value}` (Static: `{report.static_overall_status.value}`, Runtime: `{report.runtime_overall_status.value}`)",
        "",
        "## Layer Summary",
        "| Layer | Name | Static | Runtime | Findings |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ]
    for layer in report.layers:
        lines.append(
            f"| {layer.layer_id.value} | {layer.layer_name} | {layer.static_status.value} | {layer.runtime_status.value} | {len(layer.findings)} |"
        )

    for sev, title in (
        (AuditSeverity.CRITICAL, "Critical Findings"),
        (AuditSeverity.HIGH, "High Findings"),
        (AuditSeverity.MEDIUM, "Medium Findings"),
        (AuditSeverity.LOW, "Low Findings"),
    ):
        lines.extend(["", f"## {title}"])
        lines.extend(_render_findings_section(all_findings, sev))

    lines.extend(["", "## Evidence"])
    if not all_findings:
        lines.append("No violations recorded; inspected files are hashed under `discovery.source_tree_hash`.")
    else:
        for f in all_findings:
            lines.append(
                f"- `{f.finding_id}` | `{f.rule_id}` | `{f.file_path}:{f.line or 0}` | hash=`{f.source_hash or 'n/a'}` | {f.evidence_type.value}"
            )

    lines.extend(["", "## Remediation Plan"])
    if not all_findings:
        lines.append("No static remediations required.")
    else:
        for f in all_findings:
            lines.append(f"- **{f.rule_id}** (`{f.file_path}`): {f.remediation}")

    lines.extend(["", "## Runtime Verification Gaps"])
    for layer in report.layers:
        if layer.applicable:
            lines.append(f"- **{layer.layer_id.value}**: `{layer.runtime_status.value}` (runtime verification deferred to P5)")

    lines.extend(["", "## Unsupported Checks"])
    if report.unsupported_checks:
        lines.extend(f"- {u}" for u in report.unsupported_checks)
    else:
        lines.append("None beyond P5 runtime gap.")

    lines.extend(["", "## Limitations"])
    lines.extend(f"- {lim}" for lim in report.limitations)

    lines.extend(
        [
            "",
            "## Audit Metadata",
            f"- **Audit ID:** `{report.audit_id}`",
            f"- **Timestamp:** `{report.timestamp}`",
            f"- **Engine Version:** `{report.engine_version}`",
            "",
        ]
    )
    return "\n".join(lines)


def write_audit_report(report: AuditReport, output_path: Path, fmt: str = "json") -> Path:
    """Write formatted JSON or Markdown audit report to `output_path`."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    normalized = fmt.strip().lower()
    if normalized == "json":
        content = format_audit_json(report)
    elif normalized in {"md", "markdown"}:
        content = format_audit_markdown(report)
    else:
        raise ValueError(f"Unsupported report format '{fmt}'; expected json or markdown")
    target.write_text(content, encoding="utf-8")
    return target
