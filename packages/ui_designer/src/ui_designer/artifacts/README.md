# `ui_designer.artifacts`

Deterministic audit report serialization for 14-layer static audits.

## Modules & Key Symbols

- [`audit_report.py`](audit_report.py):
  - `format_audit_json(report: AuditReport) -> str`: Emits deterministic, `sort_keys=True` JSON.
  - `format_audit_markdown(report: AuditReport) -> str`: Renders a structured Markdown report with Executive Summary, Contract/Target Info, Layer Summary table (`L01`–`L14` static vs. runtime status), Severity-grouped findings (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), Evidence hashes, Remediation Plan, Runtime Verification Gaps, Unsupported Checks, and Limitations.
  - `write_audit_report(report: AuditReport, output_path: Path, fmt: str = "json") -> Path`: Writes JSON or Markdown reports to disk, creating parent directories as needed.

## Invariants & Limitations

- Formatting is pure and deterministic over `AuditReport` (`ui_designer.core.models`).
- Markdown output explicitly surfaces `Runtime Verification Gaps` (marking runtime status as deferred to P5 when unexecuted) so static audits are never mistaken for runtime passes.
