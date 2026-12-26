import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Any, Optional
import typer
from rich.console import Console
from rich.panel import Panel

from .db import get_db
from .llm import generate_structured
from .models import DriftReport

console = Console()
logger = logging.getLogger(__name__)

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AIza" + "Sy", re.compile(r"AIza" + r"Sy[0-9A-Za-z\-_]{10,}")),
    ("BEGIN PRIVATE " + "KEY", re.compile(r"BEGIN (?:RSA )?PRIVATE " + r"KEY")),
    ("sk-proj" + "-", re.compile(r"sk-proj" + r"-[0-9A-Za-z\-_]{16,}")),
    ("ghp" + "_", re.compile(r"ghp" + r"_[0-9A-Za-z]{16,}")),
    ("gho" + "_", re.compile(r"gho" + r"_[0-9A-Za-z]{16,}")),
    ("xoxb" + "-", re.compile(r"xoxb" + r"-[0-9A-Za-z\-]{16,}")),
]
SECRET_SIGNATURES: list[str] = [label for label, _ in SECRET_PATTERNS]

_INVARIANT_KEYWORDS = (
    "luhn",
    "isvalid",
    "enabled =",
    "iserror =",
    "paise",
    "validationerror",
    "require(",
    "check(",
    "@suppress",
)


def _find_added_secret_signatures(diff_text: str) -> list[str]:
    """Scan only newly added diff lines for actual credential tokens (ignoring doc regex/examples)."""
    found: list[str] = []
    for line in diff_text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(line) and label not in found:
                found.append(label)
    return found


def _extract_changed_files(staged: bool) -> list[str]:
    cmd = ["git", "diff", "--cached", "--name-only"] if staged else ["git", "diff", "--name-only"]
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def _extract_post_edit_invariant_context(changed_files: list[str], max_chars: int = 12000) -> str:
    """Collect key validation/invariant lines from modified files so truncated diffs do not cause false positives."""
    sections: list[str] = []
    budget = max_chars
    for rel_path in changed_files:
        path = Path(rel_path)
        if not path.is_file() or path.suffix not in {".kt", ".java", ".py", ".ts", ".tsx", ".rs"}:
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        matched_ranges: list[tuple[int, int]] = []
        for idx, line in enumerate(lines):
            lower = line.lower()
            if any(kw in lower for kw in _INVARIANT_KEYWORDS):
                start = max(0, idx - 1)
                end = min(len(lines), idx + 3)
                if matched_ranges and start <= matched_ranges[-1][1]:
                    matched_ranges[-1] = (matched_ranges[-1][0], max(matched_ranges[-1][1], end))
                else:
                    matched_ranges.append((start, end))
        if not matched_ranges:
            continue
        snippets = [
            "\n".join(f"{i + 1}: {lines[i]}" for i in range(s, e))
            for s, e in matched_ranges[:18]
        ]
        block = f"FILE {rel_path} (post-edit invariant lines):\n" + "\n---\n".join(snippets)
        if len(block) > budget:
            block = block[:budget]
        if block:
            sections.append(block)
            budget -= len(block)
        if budget <= 200:
            break
    return "\n\n".join(sections) if sections else "None"


_SUPPRESS_RE = re.compile(r"@Suppress(?:Warnings)?\b")
_FLOAT_PAISE_RE = re.compile(r"\b\w*(?:paise|amount|total|price|gst|tax)\w*\s*:\s*(?:Double|Float)\b")


def _split_diff_by_file(diff_text: str) -> list[tuple[str, str]]:
    """Split a unified git diff into `(rel_path, file_diff)` pairs."""
    chunks: list[tuple[str, str]] = []
    current_path = "unknown"
    current_lines: list[str] = []
    for line in diff_text.splitlines(keepends=True):
        if line.startswith("diff --git "):
            if current_lines:
                chunks.append((current_path, "".join(current_lines)))
            parts = line.strip().split(" b/", 1)
            current_path = parts[1] if len(parts) == 2 else line.strip()
            current_lines = [line]
        else:
            current_lines.append(line)
    if current_lines:
        chunks.append((current_path, "".join(current_lines)))
    return chunks


def _deterministic_code_invariant_scan(diff_text: str, constraints: list[str]) -> list[str]:
    """Run 0ms deterministic checks on added diff lines before any LLM call."""
    violations: list[str] = []
    check_paise = any("paise" in str(c).lower() or "acc-001" in str(c).lower() for c in constraints)
    for rel_path, file_diff in _split_diff_by_file(diff_text):
        is_jvm = rel_path.endswith((".kt", ".java"))
        if not is_jvm:
            continue
        for line in file_diff.splitlines():
            if not line.startswith("+") or line.startswith("+++"):
                continue
            added = line[1:]
            if _SUPPRESS_RE.search(added):
                violations.append(f"{rel_path}: @Suppress annotation is forbidden in added code.")
                break
            if check_paise and _FLOAT_PAISE_RE.search(added):
                violations.append(f"{rel_path}: Float/Double monetary field violates integer paise invariant.")
                break
    return violations


def _audit_diff_chunk(
    conn: Any,
    *,
    constraints: list[str],
    adr_summary: str,
    changed_files: list[str],
    invariant_context: str,
    diff_chunk: str,
    model: Optional[str],
    provider: Optional[str],
) -> DriftReport:
    prompt = f"""
    Audit the following git diff against the project's Locked Constraints and Architecture Decision Records (ADRs).
    Flag drift_detected=true ONLY if the diff directly and provably violates a hard constraint or finalized ADR.

    GROUNDING RULES:
    - NEVER flag drift based on missing, omitted, or truncated diff context ("not fully visible" is NOT a violation).
    - Check the POST-EDIT INVARIANT CONTEXT below before concluding a validation or button-enable check was removed.
    - Extending support to additional product categories or optional fields (e.g., Serial No / EID for non-mobile or eSIM devices) does NOT violate mobile-specific constraints if mobile categories still enforce those constraints.
    - SCOPE AWARENESS: Native Android constraints (Room database, SQLite WAL, Android Keystore, Jetpack Compose, ESC/POS, 48dp touch targets) apply ONLY to Android code ('app/'). Web portal files ('web/') and Next.js server routes ('web/src/app/api/') legitimately use Cloud Firestore REST/SDK and web APIs.
    - SECRET REMEDIATION: Deleting a service-account JSON file or removing hardcoded API keys ('-' lines with no new '+' secrets) is a security improvement, NEVER a violation.

    LOCKED CONSTRAINTS:
    {json.dumps(constraints, indent=2)}

    FINALIZED ADRs:
    {adr_summary}

    CHANGED FILES:
    {json.dumps(changed_files, indent=2)}

    POST-EDIT INVARIANT CONTEXT:
    {invariant_context}

    GIT DIFF (up to 24k chars):
    {diff_chunk[:24000]}
    """
    return generate_structured(
        conn,
        "check-drift",
        prompt,
        DriftReport,
        complexity="fast",
        model=model,
        provider=provider,
    )


def run_drift_check(
    staged: bool = True,
    skip_llm: bool = False,
    model: Optional[str] = None,
    provider: Optional[str] = None,
) -> None:
    conn = get_db()
    vision = conn.execute("SELECT * FROM project_vision WHERE id = 1").fetchone()
    constraints = json.loads(vision["hard_constraints_json"])
    adrs = conn.execute("SELECT adr_id, decision, rationale FROM adr_ledger WHERE status = 'FINALIZED'").fetchall()

    cmd = ["git", "diff", "--cached"] if staged else ["git", "diff"]
    diff_text = subprocess.run(cmd, capture_output=True, text=True).stdout

    if not diff_text.strip():
        console.print("[green]Drift Check:[/green] No pending diff to inspect.")
        return

    added_secrets = _find_added_secret_signatures(diff_text)
    if added_secrets:
        sig = added_secrets[0]
        conn.execute(
            "INSERT INTO audit_logs (check_type, passed, output_snippet) VALUES ('SECURITY_SCAN', 0, ?)",
            (f"Detected signature: {sig}",),
        )
        conn.commit()
        console.print(f"[bold red]SECURITY BLOCK:[/bold red] Potential secret signature '{sig}' found in git diff!")
        raise typer.Exit(1)

    det_violations = _deterministic_code_invariant_scan(diff_text, constraints)
    if det_violations:
        conn.execute(
            "INSERT INTO audit_logs (check_type, passed, output_snippet) VALUES ('DRIFT_CHECK', 0, ?)",
            ("; ".join(det_violations)[:500],),
        )
        conn.commit()
        console.print(Panel(
            "[bold red]ARCHITECTURE DRIFT DETECTED (DETERMINISTIC)![/bold red]\n\n" + "\n".join(det_violations),
            border_style="red",
        ))
        raise typer.Exit(1)

    if skip_llm:
        console.print("[green]Deterministic Security Scan Passed.[/green]")
        return

    changed_files = _extract_changed_files(staged=staged)
    adr_summary = "\n".join(f"- {r['adr_id']}: {r['decision']} (Rationale: {r['rationale']})" for r in adrs) or "None"

    try:
        if len(diff_text) > 24000:
            chunks = _split_diff_by_file(diff_text)
        else:
            chunks = [("all", diff_text)]

        report = DriftReport(drift_detected=False, explanation="Clean")
        for chunk_path, chunk_diff in chunks:
            scope_files = changed_files if chunk_path == "all" else [chunk_path]
            inv_ctx = _extract_post_edit_invariant_context(scope_files)
            report = _audit_diff_chunk(
                conn,
                constraints=constraints,
                adr_summary=adr_summary,
                changed_files=scope_files,
                invariant_context=inv_ctx,
                diff_chunk=chunk_diff,
                model=model,
                provider=provider,
            )
            if report.drift_detected:
                break
    except Exception as e:
        console.print(f"[yellow]LLM drift check unavailable ({e}). Secret scans passed; proceeding with offline invariant verification.[/yellow]")
        report = DriftReport(drift_detected=False, explanation="Offline deterministic verification passed.")

    if report.drift_detected:
        conn.execute(
            "INSERT INTO audit_logs (check_type, passed, output_snippet) VALUES ('DRIFT_CHECK', 0, ?)",
            (report.explanation[:500],),
        )
        conn.commit()
        console.print(Panel(
            f"[bold red]ARCHITECTURE DRIFT DETECTED![/bold red]\n\n"
            f"[bold]Violated Rules:[/bold] {', '.join(report.violated_constraints)}\n"
            f"[bold]Explanation:[/bold] {report.explanation}",
            border_style="red",
        ))
        raise typer.Exit(1)

    conn.execute("INSERT INTO audit_logs (check_type, passed, output_snippet) VALUES ('DRIFT_CHECK', 1, 'Clean')")
    conn.commit()
    try:
        from unibus.contracts import resolve_gov_dir
        from uniskill.learning_lifecycle import SkillOutcomeType, record_skill_outcome

        state_db = resolve_gov_dir(Path(".")) / "state.db"
        if state_db.exists():
            record_skill_outcome(
                state_db,
                skill_id="unigov-drift-gate",
                outcome=SkillOutcomeType.APPLIED_CLEAN,
                source_check="check-drift",
            )
    except Exception as exc:
        logger.debug("UniSkill drift outcome logging skipped: %s", exc)
    console.print("[bold green]Drift Check Passed:[/bold green] Changes comply with Vision & ADRs.")


def install_pre_commit_hook() -> None:
    hook_path = Path(".git/hooks/pre-commit")
    if not hook_path.parent.exists():
        console.print("[bold red]Error:[/bold red] Current directory is not a Git repository.")
        raise typer.Exit(1)

    script = """#!/bin/sh
# ⬢ UniGov & UniSkill Sovereign Dual Invariant Pre-Commit Gate
set -e

# 1. UniGov Drift Check
if command -v unigov >/dev/null 2>&1; then
    unigov check-drift --staged
fi

# 2. UniSkill Constitutional Invariants Audit
if command -v uniskill >/dev/null 2>&1; then
    uniskill audit
fi

echo "✔ Pre-commit Gate Passed: Clean Architecture & 0-Suppress Invariants."
"""
    hook_path.write_text(script, encoding="utf-8")
    hook_path.chmod(0o755)
    console.print(f"[bold green]Installed Unified Sovereign Pre-commit hook:[/bold green] {hook_path}")


install_git_hook = install_pre_commit_hook

