"""Deterministic Policy-Gated & Calibrated Next-Task Advisor for UniGov / UniForge.

Combines:
1. Stage A — Conjunctive Deterministic Veto Gates (Risk Tier, Domain Policy, Spec Completeness,
   Path Confinement, Circuit Breaker). Confidence NEVER overrides a sensitive capability gate.
2. Stage B — Calibrated Confidence (Wilson/Beta-style Lower Confidence Bound over verification
   history + Normalized Specification Entropy) -> 3 Inline UX Bands:
     - BAND_1_AUTO_EXECUTE (>= 0.95 & Gate=1 & LOW risk & AUTO_IF_CONFIDENT)
     - BAND_2_GOLDEN_PROMPT (0.75..0.94 or MEDIUM risk)
     - BAND_3_DECISION_CARD (< 0.75 or HIGH/EXTREME risk / policy-blocked)
3. Golden Prompt Compiler — zero-bloat, injection-fenced next-task prompt.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any

from .path_confinement import PathConfinementError, resolve_confined_path

SENSITIVE_PATH_PATTERNS = (
    "androidmanifest.xml",
    "network_security_config",
    "package.json",
    "build.gradle",
    "cargo.toml",
    "pyproject.toml",
    "migrations/",
    "migration",
    ".env",
    "auth",
    "keystore",
    "rls",
)

HIGH_RISK_KEYWORDS = (
    "migration",
    "drop table",
    "alter table",
    "auth",
    "oauth",
    "jwt",
    "keystore",
    "secret",
    "paise",
    "ledger",
    "gst",
    "payment",
    "delete",
    "rollback",
)

FORBIDDEN_SHELL_OPS = (";", "&&", "||", "|", "`", "$(", ">", "<")


def _safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except (ValueError, TypeError):
        pass
    return []


def _wilson_lcb(passes: int, total: int, z: float = 1.645) -> float:
    """5th-percentile Wilson-style lower confidence bound with Laplace prior (2, 1).

    Prevents 1/1 small-sample luck from reaching >= 0.95.
    """
    adj_n = total + 3
    adj_p = (passes + 2) / adj_n
    denom = 1.0 + (z * z) / adj_n
    center = adj_p + (z * z) / (2.0 * adj_n)
    margin = z * math.sqrt((adj_p * (1.0 - adj_p) + (z * z) / (4.0 * adj_n)) / adj_n)
    return max(0.0, min(1.0, (center - margin) / denom))


def _is_sensitive_task(
    title: str,
    description: str,
    target_files: list[str],
    risk_tier: str,
) -> tuple[bool, str | None]:
    tier = (risk_tier or "MEDIUM").upper()
    if tier in {"HIGH", "EXTREME"}:
        return True, f"risk_tier={tier}"
    lowered_files = [f.lower() for f in target_files]
    for fpath in lowered_files:
        for pat in SENSITIVE_PATH_PATTERNS:
            if pat in fpath:
                return True, f"sensitive_path:{pat}"
    combined_text = f"{title} {description}".lower()
    for kw in HIGH_RISK_KEYWORDS:
        if kw in combined_text:
            return True, f"sensitive_domain:{kw}"
    return False, None


def _select_next_ready_task(
    conn: sqlite3.Connection,
    completed_task_id: str,
    unlocked_dependents: list[str] | None = None,
) -> tuple[sqlite3.Row | None, int]:
    unlocked = list(unlocked_dependents or [])
    ready_rows = conn.execute(
        "SELECT * FROM tasks WHERE level = 'TASK' AND status = 'READY' ORDER BY rowid ASC"
    ).fetchall()
    if not ready_rows:
        return None, 0
    if unlocked:
        for row in ready_rows:
            if row["task_id"] in unlocked:
                return row, len(ready_rows)
    # Prefer sibling under same parent
    parent_row = conn.execute(
        "SELECT parent_id FROM tasks WHERE task_id = ?", (completed_task_id,)
    ).fetchone()
    if parent_row and parent_row["parent_id"]:
        for row in ready_rows:
            if row["parent_id"] == parent_row["parent_id"]:
                return row, len(ready_rows)
    return ready_rows[0], len(ready_rows)


def _fetch_locked_invariants(conn: sqlite3.Connection, limit: int = 4) -> list[str]:
    try:
        rows = conn.execute(
            "SELECT invariant_id, title FROM invariants WHERE enforcement = 'BLOCK_BUILD' ORDER BY rowid ASC LIMIT ?",
            (limit,),
        ).fetchall()
        return [f"{r['invariant_id']}: {r['title']}" for r in rows if r["title"]]
    except sqlite3.OperationalError:
        return []


def _fetch_history_counts(conn: sqlite3.Connection) -> tuple[int, int]:
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS total, SUM(CASE WHEN passed = 1 THEN 1 ELSE 0 END) AS passes FROM audit_logs"
        ).fetchone()
        if row and row["total"]:
            return int(row["passes"] or 0), int(row["total"])
    except sqlite3.OperationalError:
        pass
    return 0, 0


def compile_golden_prompt(
    *,
    task_row: sqlite3.Row,
    target_files: list[str],
    verify_cmd: str,
    locked_invariants: list[str],
    confidence_score: float,
    blocking_reasons: list[str],
    clarify_questions: list[str],
) -> str:
    """Compile a compact, injection-fenced next-task prompt (<= 350 tokens)."""
    lines = [
        f"Next Task [{task_row['task_id']}]: {task_row['title']}",
        f"Confidence: {round(confidence_score * 100, 1)}% | Risk: {(task_row['risk_tier'] or 'MEDIUM').upper()}",
    ]
    if target_files:
        lines.append("Target Files: " + ", ".join(target_files[:5]))
    else:
        lines.append("Target Files: (unspecified - locate before editing)")
    if verify_cmd:
        lines.append(f"Verify Command: {verify_cmd}")
    if locked_invariants:
        lines.append("Locked Constraints:")
        for inv in locked_invariants[:4]:
            lines.append(f"  - {inv[:120]}")
    if blocking_reasons:
        lines.append("Policy / Gate Notes: " + "; ".join(blocking_reasons))
    if clarify_questions:
        lines.append("Clarify to Unlock Auto-Run:")
        for idx, q in enumerate(clarify_questions[:3], start=1):
            lines.append(f"  Q{idx}: {q}")
    desc = str(task_row["description"] or "").strip()[:300]
    if desc:
        lines.append(f"<task-context>{desc}</task-context>")
    return "\n".join(lines)


def recommend_next_task(
    conn: sqlite3.Connection,
    *,
    completed_task_id: str,
    workspace_root: str | Path,
    unlocked_dependents: list[str] | None = None,
    consecutive_auto_count: int = 0,
    max_consecutive_auto: int = 2,
) -> dict[str, Any]:
    """Evaluate next READY task using Deterministic Policy Gates + Calibrated Confidence."""
    next_row, ready_count = _select_next_ready_task(conn, completed_task_id, unlocked_dependents)
    if next_row is None:
        return {
            "has_next": False,
            "mode": "NONE",
            "band": "NONE",
            "next_task_id": None,
            "title": None,
            "confidence_score": 0.0,
            "gate_passed": False,
            "blocking_reasons": ["No READY tasks remaining in DAG."],
            "suggested_prompt": "",
        }

    ws_path = Path(workspace_root).resolve()
    target_files = _safe_json_list(next_row["target_files_json"] if "target_files_json" in next_row.keys() else None)
    verify_cmd = str(next_row["verify_cmd"] or "").strip() if "verify_cmd" in next_row.keys() else ""
    acceptance = _safe_json_list(
        next_row["acceptance_criteria_json"] if "acceptance_criteria_json" in next_row.keys() else None
    )
    risk_tier = str(next_row["risk_tier"] or "MEDIUM").upper() if "risk_tier" in next_row.keys() else "MEDIUM"
    auto_policy = (
        str(next_row["auto_execute_policy"] or "SUGGEST_ONLY").upper()
        if "auto_execute_policy" in next_row.keys()
        else "SUGGEST_ONLY"
    )

    # Stage A: Hard Deterministic Veto Gates
    blocking_reasons: list[str] = []
    clarify_questions: list[str] = []

    is_sensitive, sensitive_reason = _is_sensitive_task(
        str(next_row["title"]), str(next_row["description"]), target_files, risk_tier
    )
    if is_sensitive and sensitive_reason:
        blocking_reasons.append(sensitive_reason)
    if risk_tier != "LOW":
        blocking_reasons.append(f"risk_tier={risk_tier} requires human confirmation")
    if auto_policy == "REQUIRE_HUMAN":
        blocking_reasons.append("auto_execute_policy=REQUIRE_HUMAN")
    if consecutive_auto_count >= max_consecutive_auto:
        blocking_reasons.append(f"circuit_breaker:{consecutive_auto_count}/{max_consecutive_auto}")

    if not target_files:
        blocking_reasons.append("missing_target_files")
        clarify_questions.append("Which exact files should be modified?")
    elif len(target_files) > 5:
        blocking_reasons.append("blast_radius_gt_5_files")
    else:
        for rel in target_files:
            try:
                resolve_confined_path(rel, ws_path, allow_internal=False, require_exists=False)
            except PathConfinementError:
                blocking_reasons.append(f"path_confinement_violation:{rel}")

    if not verify_cmd:
        blocking_reasons.append("missing_verify_cmd")
        clarify_questions.append("Which verification command proves this task?")
    elif any(op in verify_cmd for op in FORBIDDEN_SHELL_OPS):
        blocking_reasons.append("unsafe_verify_cmd_operator")

    if not acceptance:
        blocking_reasons.append("missing_acceptance_criteria")
        clarify_questions.append("What exact acceptance criteria must pass?")

    gate_passed = len(blocking_reasons) == 0

    # Stage B: Calibrated Posterior Confidence (Beta/Wilson LCB + Spec Entropy)
    passes, total = _fetch_history_counts(conn)
    hist_lcb = _wilson_lcb(passes, total)

    unresolved_axes = 0
    if not target_files:
        unresolved_axes += 1
    if not verify_cmd:
        unresolved_axes += 1
    if not acceptance:
        unresolved_axes += 1
    if ready_count > 1:
        unresolved_axes += 1
    spec_entropy = unresolved_axes / 4.0

    # Combine calibrated history + spec certainty (penalize high entropy)
    raw_confidence = hist_lcb * (1.0 - 0.35 * spec_entropy)
    if gate_passed and passes >= 15 and total >= 15 and spec_entropy == 0.0:
        # Mature verified history + zero entropy + gate passed
        calibrated = max(raw_confidence, 0.95) if hist_lcb >= 0.80 else raw_confidence
    else:
        calibrated = min(raw_confidence, 0.94) if not gate_passed or total < 5 else raw_confidence
    calibrated = round(max(0.0, min(0.99, calibrated)), 4)

    # 3 UX Bands
    if gate_passed and calibrated >= 0.95 and auto_policy == "AUTO_IF_CONFIDENT":
        mode = "AUTO_EXECUTE"
        band = "BAND_1_AUTO_EXECUTE"
    elif calibrated >= 0.75 and risk_tier in {"LOW", "MEDIUM"} and not is_sensitive:
        mode = "SUGGEST_PROMPT"
        band = "BAND_2_GOLDEN_PROMPT"
    else:
        mode = "DECISION_CARD"
        band = "BAND_3_DECISION_CARD"

    locked_invariants = _fetch_locked_invariants(conn)
    prompt = compile_golden_prompt(
        task_row=next_row,
        target_files=target_files,
        verify_cmd=verify_cmd,
        locked_invariants=locked_invariants,
        confidence_score=calibrated,
        blocking_reasons=blocking_reasons,
        clarify_questions=clarify_questions,
    )

    return {
        "has_next": True,
        "mode": mode,
        "band": band,
        "next_task_id": str(next_row["task_id"]),
        "title": str(next_row["title"]),
        "risk_tier": risk_tier,
        "auto_execute_policy": auto_policy,
        "confidence_score": calibrated,
        "hist_lcb": round(hist_lcb, 4),
        "spec_entropy": round(spec_entropy, 4),
        "gate_passed": gate_passed,
        "blocking_reasons": blocking_reasons,
        "clarify_questions": clarify_questions,
        "target_files": target_files,
        "verify_cmd": verify_cmd,
        "suggested_prompt": prompt,
    }
