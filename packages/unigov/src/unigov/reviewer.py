import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional
import sqlite3
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from .models import AgentExecutionPlan
from .path_confinement import (
    PathConfinementError,
    canonical_relative_posix,
    get_root_identity,
    resolve_confined_path,
)

console = Console()

SUPPRESSION_SIGNALS = [
    re.compile(r"@Suppress\b"),
    re.compile(r"//\s*@ts-ignore\b"),
    re.compile(r"//\s*@ts-nocheck\b"),
    re.compile(r"//\s*eslint-disable\b"),
    re.compile(r"#\s*noqa\b"),
    re.compile(r"#\s*pylint:\s*disable\b"),
    re.compile(r"#\s*type:\s*ignore\b"),
]

SECRET_SIGNATURES = [
    "AIzaSy",
    "BEGIN PRIVATE KEY",
    "BEGIN RSA PRIVATE KEY",
    "sk-proj-",
    "ghp_",
    r"AKIA[0-9A-Z]{16}",
]

FINANCIAL_PATH_KEYWORDS = {
    "pos", "retail", "invoice", "billing", "cart",
    "payment", "ledger", "accounting", "money", "paise", "price", "tax"
}


@dataclass
class QualityGateResult:
    files_touched: int
    insertions: int
    deletions: int
    suppression_violations: List[str]
    secret_violations: List[str]
    financial_violations: List[str]
    risk_level: str
    tripwire_alerts: List[str] = field(default_factory=list)
    checker_failures: List[str] = field(default_factory=list)
    confinement_violations: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return (
            len(self.suppression_violations) == 0
            and len(self.secret_violations) == 0
            and len(self.financial_violations) == 0
            and len(self.tripwire_alerts) == 0
            and len(self.checker_failures) == 0
            and len(self.confinement_violations) == 0
        )


def review_execution_plan(
    plan: AgentExecutionPlan,
    conn: Optional[sqlite3.Connection] = None,
    *,
    require_baseline_check: bool = True,
    workspace_root: Optional[Path] = None,
    expected_root_identity: Optional[tuple[int, int]] = None,
) -> QualityGateResult:
    """Pre-apply automated code review checking:
    1. Canonical path confinement inside authorized workspace_root.
    2. Constitutional Law-000: Zero @Suppress / ignore / noqa shortcuts.
    3. Zero Secret Leaks.
    4. Law ACC-001: Integer paise financial invariants.
    5. Blast-radius and insertion/deletion accounting.
    6. M0-BASELINE tripwire checks on canonical touched files.
    """
    files_touched = len(plan.patches)
    insertions = 0
    deletions = 0
    suppression_violations: List[str] = []
    secret_violations: List[str] = []
    financial_violations: List[str] = []
    tripwire_alerts: List[str] = []
    checker_failures: List[str] = []
    confinement_violations: List[str] = []

    root_identity: Optional[tuple[int, int]] = None
    try:
        actual_identity = get_root_identity(workspace_root)
        if expected_root_identity is not None and actual_identity != expected_root_identity:
            raise PathConfinementError(
                f"Workspace root identity changed: expected {expected_root_identity}, got {actual_identity}"
            )
        root_identity = actual_identity
    except PathConfinementError as exc:
        confinement_violations.append(f"Workspace root confinement failed: {exc}")

    canonical_paths_by_index: dict[int, str] = {}
    if root_identity is not None:
        for idx, patch in enumerate(plan.patches):
            try:
                resolved = resolve_confined_path(
                    patch.file_path,
                    workspace_root,
                    allow_internal=False,
                    require_exists=False,
                    reject_hardlinks=True,
                    expected_root_identity=root_identity,
                )
                canonical_paths_by_index[idx] = canonical_relative_posix(
                    resolved,
                    workspace_root,
                    allow_internal=False,
                    expected_root_identity=root_identity,
                )
            except PathConfinementError as exc:
                confinement_violations.append(f"{patch.file_path}: {exc}")

    if conn is not None:
        try:
            from .baseline import check_baseline_tripwire
            touched_paths = [
                canonical_paths_by_index.get(idx, p.file_path)
                for idx, p in enumerate(plan.patches)
            ]
            raw_alerts = check_baseline_tripwire(touched_paths, conn)
            for a in raw_alerts:
                tests_str = ", ".join(Path(t).name for t in a["related_tests"]) if a["related_tests"] else "None identified"
                tripwire_alerts.append(
                    f"Touched M0-BASELINE file '{a['file']}' in subsystem '{a['subsystem']}'. Linked test suites: {tests_str}"
                )
        except Exception as exc:
            checker_failures.append(f"Baseline tripwire checker failed: {exc}")
    elif require_baseline_check:
        checker_failures.append(
            "Baseline tripwire checker unavailable: database connection required for patch authorization"
        )

    for idx, patch in enumerate(plan.patches):
        effective_path = canonical_paths_by_index.get(idx, patch.file_path)
        file_path_lower = effective_path.lower()
        is_financial = any(k in file_path_lower for k in FINANCIAL_PATH_KEYWORDS)

        all_added_text = []
        if patch.is_new_file and patch.new_file_content:
            all_added_text.append(patch.new_file_content)
            insertions += len(patch.new_file_content.splitlines())
        else:
            for edit in patch.edits:
                deletions += len(edit.search.splitlines())
                insertions += len(edit.replace.splitlines())
                all_added_text.append(edit.replace)

        content_to_check = "\n".join(all_added_text)

        # 1. Check for suppressions & shortcuts (Constitutional Law-000)
        for pat in SUPPRESSION_SIGNALS:
            for match in pat.finditer(content_to_check):
                suppression_violations.append(f"{patch.file_path}: Found shortcut '{match.group(0)}'")

        # 2. Check for secret signatures
        for sig in SECRET_SIGNATURES:
            if sig.startswith("AKIA"):
                if re.search(sig, content_to_check):
                    secret_violations.append(f"{patch.file_path}: Potential AWS Access Key")
            elif sig in content_to_check:
                secret_violations.append(f"{patch.file_path}: Potential secret signature '{sig}'")

        # 3. Check for floating-point math in financial files (Law ACC-001)
        if is_financial:
            float_mult = re.findall(r"[\w.]+\s*\*\s*0\.\d+", content_to_check)
            if float_mult:
                financial_violations.append(
                    f"{patch.file_path}: Law ACC-001 Warning - Floating point multiplication detected ({', '.join(float_mult)}). Use integer paise math."
                )

    # Determine blast radius risk level
    if (
        suppression_violations
        or secret_violations
        or financial_violations
        or tripwire_alerts
        or checker_failures
        or confinement_violations
    ):
        risk_level = "HIGH"
    elif files_touched > 3 or insertions > 150:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    return QualityGateResult(
        files_touched=files_touched,
        insertions=insertions,
        deletions=deletions,
        suppression_violations=suppression_violations,
        secret_violations=secret_violations,
        financial_violations=financial_violations,
        tripwire_alerts=tripwire_alerts,
        checker_failures=checker_failures,
        confinement_violations=confinement_violations,
        risk_level=risk_level,
    )


def print_quality_gate_table(res: QualityGateResult) -> None:
    table = Table(title="Pre-Apply Quality Gate & Blast Radius", border_style="cyan")
    table.add_column("Metric / Check", style="bold")
    table.add_column("Status / Measurement", style="white")

    risk_style = {"LOW": "green", "MEDIUM": "yellow", "HIGH": "bold red"}.get(res.risk_level, "white")
    table.add_row("Blast Radius Risk", f"[{risk_style}]{res.risk_level}[/{risk_style}]")
    table.add_row("Files Touched", str(res.files_touched))
    table.add_row("Code Delta", f"[green]+{res.insertions}[/green] / [red]-{res.deletions}[/red]")

    # Suppressions
    if res.suppression_violations:
        table.add_row("Law-000 Zero-Shortcut", f"[bold red]FAILED ({len(res.suppression_violations)} shortcuts found)[/bold red]")
    else:
        table.add_row("Law-000 Zero-Shortcut", "[green]PASSED (Zero shortcuts)[/green]")

    # Secrets
    if res.secret_violations:
        table.add_row("Secret Signature Scan", f"[bold red]FAILED ({len(res.secret_violations)} signatures found)[/bold red]")
    else:
        table.add_row("Secret Signature Scan", "[green]PASSED (Zero secrets)[/green]")

    # Financial Invariants
    if res.financial_violations:
        table.add_row("Law ACC-001 (Integer Paise)", f"[bold red]FAILED ({len(res.financial_violations)} float operations)[/bold red]")
    else:
        table.add_row("Law ACC-001 (Integer Paise)", "[green]PASSED[/green]")

    # M0-BASELINE Tripwire
    if res.tripwire_alerts:
        table.add_row("M0-BASELINE Tripwire", f"[bold red]FAILED ({len(res.tripwire_alerts)} baseline files touched)[/bold red]")
    else:
        table.add_row("M0-BASELINE Tripwire", "[green]PASSED (No baseline regressions)[/green]")

    # Checker Failures
    if res.checker_failures:
        table.add_row("Checker Integrity", f"[bold red]FAILED ({len(res.checker_failures)} checker errors)[/bold red]")
    else:
        table.add_row("Checker Integrity", "[green]PASSED[/green]")

    # Path Confinement
    if res.confinement_violations:
        table.add_row("Path Confinement", f"[bold red]FAILED ({len(res.confinement_violations)} confinement violations)[/bold red]")
    else:
        table.add_row("Path Confinement", "[green]PASSED (Workspace confined)[/green]")

    console.print(table)

    if res.checker_failures:
        console.print(Panel("\n".join(f"• {v}" for v in res.checker_failures), title="[bold red]Checker Failures Blocked (Fail-Closed)[/bold red]", border_style="red"))
    if res.tripwire_alerts:
        console.print(Panel("\n".join(f"• {v}" for v in res.tripwire_alerts), title="[bold red]M0-BASELINE Tripwire Blocked[/bold red]", border_style="red"))
    if res.suppression_violations:
        console.print(Panel("\n".join(f"• {v}" for v in res.suppression_violations), title="[bold red]Shortcut Violations Blocked[/bold red]", border_style="red"))
    if res.secret_violations:
        console.print(Panel("\n".join(f"• {v}" for v in res.secret_violations), title="[bold red]Secret Signatures Blocked[/bold red]", border_style="red"))
    if res.financial_violations:
        console.print(Panel("\n".join(f"• {v}" for v in res.financial_violations), title="[bold red]Financial Float Violations Blocked[/bold red]", border_style="red"))
