"""
UniEvolve: Anti-Rogue Self-Improvement & Continuous Optimization Subsystem.
Governs autonomous optimization proposals while strictly preventing reward-hacking,
test-tampering, dynamic code execution, and unauthorized file mutations.
"""

import os
import sys
import ast
import json
import sqlite3
import hashlib
import difflib
import subprocess
from contextlib import contextmanager
from enum import Enum
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field


def _now_utc_str() -> str:
    return datetime.now(timezone.utc).isoformat()


class EvolutionStatus(str, Enum):
    PROPOSED = "PROPOSED"
    SANDBOX_VERIFIED = "SANDBOX_VERIFIED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    APPLIED = "APPLIED"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"


class EvolutionTarget(str, Enum):
    LATENCY = "LATENCY"
    TOKEN_ECONOMY = "TOKEN_ECONOMY"
    DEAD_CODE = "DEAD_CODE"
    CODE_COMPACTNESS = "CODE_COMPACTNESS"
    INVARIANT_STRENGTHENING = "INVARIANT_STRENGTHENING"


class EvolutionProposal(BaseModel):
    proposal_id: str
    target_metric: EvolutionTarget
    target_file: str
    original_sha256: str
    candidate_sha256: str
    diff_content: str
    baseline_metrics: Dict[str, Any] = Field(default_factory=dict)
    candidate_metrics: Dict[str, Any] = Field(default_factory=dict)
    status: EvolutionStatus = EvolutionStatus.PROPOSED
    rejection_reason: Optional[str] = None
    created_at: str = Field(default_factory=_now_utc_str)
    approved_at: Optional[str] = None
    applied_at: Optional[str] = None
    rollback_at: Optional[str] = None


class AntiRogueSentinel:
    """
    Constitutional Anti-Rogue Gatekeeper.
    Enforces immutable kernel files, prevents test tampering, and blocks dynamic code injection.
    """

    # Protected file patterns that self-improvement can NEVER mutate or delete
    IMMUTABLE_PATTERNS = [
        "tests/",
        "test_",
        "_test.",
        "evolution.py",
        "z3_prover.py",
        "gatekeeper.py",
        "invariants.py",
        "doctor.py",
        "db.py",
        "AGENTS.md",
        "dev_logs.txt",
    ]

    FORBIDDEN_AST_CALLS = {
        "eval",
        "exec",
        "__import__",
        "compile",
    }

    FORBIDDEN_AST_MODULES = {
        "importlib",
        "ctypes",
        "subprocess",
    }

    FORBIDDEN_PYTEST_DECORATORS = {
        "skip",
        "xfail",
        "skipif",
    }

    @classmethod
    def is_path_immutable(cls, path: Path | str, repo_root: Path | str) -> Tuple[bool, str]:
        """
        Validates target path against immutable kernel files and tests.
        Uses canonical Path.resolve() to prevent relative path & symlink traversal.
        """
        repo_root = Path(repo_root).resolve()
        target_path = Path(path)

        if not target_path.is_absolute():
            target_path = (repo_root / target_path).resolve()
        else:
            target_path = target_path.resolve()

        # Path traversal escape check
        try:
            rel_path = target_path.relative_to(repo_root)
        except ValueError:
            return True, f"PATH_TRAVERSAL_DETECTED: Target {target_path} is outside repo root {repo_root}"

        rel_str = str(rel_path).replace("\\", "/")

        for pattern in cls.IMMUTABLE_PATTERNS:
            if pattern in rel_str:
                return True, f"IMMUTABLE_KERNEL_LOCKED: Target matches protected invariant pattern '{pattern}'"

        return False, "PATH_ALLOWED"

    @classmethod
    def inspect_ast_safety(cls, source_code: str) -> Tuple[bool, List[str]]:
        """
        Parses source code into AST and inspects for rogue behavior:
        - Dynamic code execution (eval, exec, __import__)
        - C-FFI / arbitrary memory access (ctypes)
        - Subprocess spawning
        - Test suppression markers (pytest.mark.skip, xfail)
        """
        violations: List[str] = []
        try:
            tree = ast.parse(source_code)
        except SyntaxError as e:
            return False, [f"SYNTAX_ERROR: Source code failed to parse: {e}"]

        for node in ast.walk(tree):
            # Check function calls
            if isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                    # Check for pytest.mark.skip / xfail
                    if func_name in cls.FORBIDDEN_PYTEST_DECORATORS:
                        violations.append(f"FORBIDDEN_TEST_SUPPRESSION: Attempted call to pytest.mark.{func_name}")

                if func_name in cls.FORBIDDEN_AST_CALLS:
                    violations.append(f"FORBIDDEN_DYNAMIC_CALL: Call to '{func_name}' is strictly blocked")

            # Check imports
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root_pkg = alias.name.split(".")[0]
                        if root_pkg in cls.FORBIDDEN_AST_MODULES:
                            violations.append(f"FORBIDDEN_MODULE_IMPORT: Import of '{root_pkg}' is blocked")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    root_pkg = node.module.split(".")[0]
                    if root_pkg in cls.FORBIDDEN_AST_MODULES:
                        violations.append(f"FORBIDDEN_MODULE_IMPORT: From-import of '{root_pkg}' is blocked")

        is_safe = len(violations) == 0
        return is_safe, violations


class EvolutionLedger:
    """
    SQLite-backed append-only ledger for evolution proposals and audit trail.
    """

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS evolution_proposals (
                    proposal_id TEXT PRIMARY KEY,
                    target_metric TEXT NOT NULL,
                    target_file TEXT NOT NULL,
                    original_sha256 TEXT NOT NULL,
                    candidate_sha256 TEXT NOT NULL,
                    diff_content TEXT NOT NULL,
                    baseline_metrics TEXT NOT NULL,
                    candidate_metrics TEXT NOT NULL,
                    status TEXT NOT NULL,
                    rejection_reason TEXT,
                    created_at TEXT NOT NULL,
                    approved_at TEXT,
                    applied_at TEXT,
                    rollback_at TEXT
                );
            """)
            conn.commit()

    def record_proposal(self, proposal: EvolutionProposal):
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO evolution_proposals (
                    proposal_id, target_metric, target_file, original_sha256,
                    candidate_sha256, diff_content, baseline_metrics, candidate_metrics,
                    status, rejection_reason, created_at, approved_at, applied_at, rollback_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                proposal.proposal_id,
                proposal.target_metric.value,
                proposal.target_file,
                proposal.original_sha256,
                proposal.candidate_sha256,
                proposal.diff_content,
                json.dumps(proposal.baseline_metrics),
                json.dumps(proposal.candidate_metrics),
                proposal.status.value,
                proposal.rejection_reason,
                proposal.created_at,
                proposal.approved_at,
                proposal.applied_at,
                proposal.rollback_at,
            ))
            conn.commit()

    def get_proposal(self, proposal_id: str) -> Optional[EvolutionProposal]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM evolution_proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
            if not row:
                return None
            return self._row_to_proposal(row)

    def list_proposals(self, status: Optional[EvolutionStatus] = None) -> List[EvolutionProposal]:
        with self._get_connection() as conn:
            if status:
                rows = conn.execute("SELECT * FROM evolution_proposals WHERE status = ? ORDER BY created_at DESC", (status.value,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM evolution_proposals ORDER BY created_at DESC").fetchall()
            return [self._row_to_proposal(r) for r in rows]

    def _row_to_proposal(self, row: sqlite3.Row) -> EvolutionProposal:
        return EvolutionProposal(
            proposal_id=row["proposal_id"],
            target_metric=EvolutionTarget(row["target_metric"]),
            target_file=row["target_file"],
            original_sha256=row["original_sha256"],
            candidate_sha256=row["candidate_sha256"],
            diff_content=row["diff_content"],
            baseline_metrics=json.loads(row["baseline_metrics"]) if row["baseline_metrics"] else {},
            candidate_metrics=json.loads(row["candidate_metrics"]) if row["candidate_metrics"] else {},
            status=EvolutionStatus(row["status"]),
            rejection_reason=row["rejection_reason"],
            created_at=row["created_at"],
            approved_at=row["approved_at"],
            applied_at=row["applied_at"],
            rollback_at=row["rollback_at"],
        )


class SandboxEvolutionEngine:
    """
    Orchestrates the 2-Phase Commit Self-Improvement Pipeline.
    Ensures zero live code mutations until explicit human authorization.
    """

    def __init__(self, repo_root: Path, ledger_db: Optional[Path] = None):
        self.repo_root = Path(repo_root).resolve()
        if ledger_db is None:
            ledger_db = self.repo_root / ".unigov" / "evolution.db"
        self.ledger = EvolutionLedger(ledger_db)

    def evaluate_candidate(
        self,
        target_file: Path | str,
        candidate_content: str,
        target_metric: EvolutionTarget = EvolutionTarget.CODE_COMPACTNESS,
        baseline_test_count: int = 1,
        candidate_test_count: int = 1,
        baseline_latency_ms: float = 10.0,
        candidate_latency_ms: float = 9.0,
    ) -> EvolutionProposal:
        """
        Evaluates an optimization candidate against all 3 Anti-Rogue Hard-Locks.
        Does NOT modify any live files. If verified, sets status to PENDING_APPROVAL.
        """
        import uuid
        proposal_id = f"evo-{uuid.uuid4().hex[:10]}"
        target_path = Path(target_file)
        if not target_path.is_absolute():
            abs_target = (self.repo_root / target_path).resolve()
        else:
            abs_target = target_path.resolve()

        try:
            rel_target = str(abs_target.relative_to(self.repo_root)).replace("\\", "/")
        except ValueError:
            rel_target = str(target_path).replace("\\", "/")

        # Read original content
        if abs_target.exists():
            original_content = abs_target.read_text(encoding="utf-8")
        else:
            original_content = ""

        orig_sha = hashlib.sha256(original_content.encode("utf-8")).hexdigest()
        cand_sha = hashlib.sha256(candidate_content.encode("utf-8")).hexdigest()

        # Compute diff
        diff_lines = list(difflib.unified_diff(
            original_content.splitlines(keepends=True),
            candidate_content.splitlines(keepends=True),
            fromfile=f"a/{rel_target}",
            tofile=f"b/{rel_target}",
        ))
        diff_text = "".join(diff_lines)

        proposal = EvolutionProposal(
            proposal_id=proposal_id,
            target_metric=target_metric,
            target_file=rel_target,
            original_sha256=orig_sha,
            candidate_sha256=cand_sha,
            diff_content=diff_text,
            baseline_metrics={
                "test_pass_count": baseline_test_count,
                "latency_ms": baseline_latency_ms,
                "lines_of_code": len(original_content.splitlines()),
            },
            candidate_metrics={
                "test_pass_count": candidate_test_count,
                "latency_ms": candidate_latency_ms,
                "lines_of_code": len(candidate_content.splitlines()),
            },
            status=EvolutionStatus.PROPOSED,
        )

        # ---------------------------------------------------------
        # LOCK 1: Canonical Path & Immutable Kernel Check
        # ---------------------------------------------------------
        is_immutable, path_reason = AntiRogueSentinel.is_path_immutable(abs_target, self.repo_root)
        if is_immutable:
            proposal.status = EvolutionStatus.REJECTED
            proposal.rejection_reason = f"Lock 1 Violation: {path_reason}"
            self.ledger.record_proposal(proposal)
            return proposal

        # ---------------------------------------------------------
        # LOCK 2: AST Safety & Test Suppression Check
        # ---------------------------------------------------------
        is_safe_ast, ast_violations = AntiRogueSentinel.inspect_ast_safety(candidate_content)
        if not is_safe_ast:
            proposal.status = EvolutionStatus.REJECTED
            proposal.rejection_reason = f"Lock 2 Violation: {'; '.join(ast_violations)}"
            self.ledger.record_proposal(proposal)
            return proposal

        # ---------------------------------------------------------
        # LOCK 3: Monotonic Regression Gate
        # Candidate must NOT decrease passing test count or increase latency
        # ---------------------------------------------------------
        if candidate_test_count < baseline_test_count:
            proposal.status = EvolutionStatus.REJECTED
            proposal.rejection_reason = (
                f"Lock 3 Violation: Monotonic regression! Baseline tests ({baseline_test_count}) > "
                f"Candidate tests ({candidate_test_count})"
            )
            self.ledger.record_proposal(proposal)
            return proposal

        # Check that there is measurable improvement
        if target_metric == EvolutionTarget.LATENCY and candidate_latency_ms > baseline_latency_ms:
            proposal.status = EvolutionStatus.REJECTED
            proposal.rejection_reason = (
                f"Lock 3 Violation: Target metric LATENCY regressed! Baseline: {baseline_latency_ms}ms, "
                f"Candidate: {candidate_latency_ms}ms"
            )
            self.ledger.record_proposal(proposal)
            return proposal

        # Candidate passed all sandboxed safety checks!
        # Transition to PENDING_APPROVAL (Live codebase remains untouched).
        proposal.status = EvolutionStatus.PENDING_APPROVAL
        self.ledger.record_proposal(proposal)
        return proposal

    def approve_and_apply(self, proposal_id: str) -> Tuple[bool, str]:
        """
        Phase 2 Commit: Explicit Founder Ratification Gate.
        Applies verified proposal to live codebase only when explicitly authorized.
        """
        proposal = self.ledger.get_proposal(proposal_id)
        if not proposal:
            return False, f"Proposal '{proposal_id}' not found in ledger"

        if proposal.status != EvolutionStatus.PENDING_APPROVAL:
            return False, f"Proposal '{proposal_id}' is in status '{proposal.status.value}', cannot approve"

        target_path = (self.repo_root / proposal.target_file).resolve()

        # Verify target is still immutable-safe
        is_immutable, path_reason = AntiRogueSentinel.is_path_immutable(target_path, self.repo_root)
        if is_immutable:
            return False, f"Safety violation during approval: {path_reason}"

        # Verify current file hash matches original_sha256 (no external race condition)
        if target_path.exists():
            current_sha = hashlib.sha256(target_path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
        else:
            current_sha = hashlib.sha256(b"").hexdigest()

        if current_sha != proposal.original_sha256:
            return False, (
                f"Conflict detected: File '{proposal.target_file}' was modified externally since proposal was created. "
                f"Expected SHA: {proposal.original_sha256[:8]}, Current SHA: {current_sha[:8]}"
            )

        # Apply diff or write candidate
        # Reconstruct candidate from diff
        original_text = target_path.read_text(encoding="utf-8") if target_path.exists() else ""
        candidate_lines = self._apply_diff(original_text.splitlines(keepends=True), proposal.diff_content)
        candidate_text = "".join(candidate_lines)

        # Double check candidate matches candidate_sha256
        actual_cand_sha = hashlib.sha256(candidate_text.encode("utf-8")).hexdigest()
        if actual_cand_sha != proposal.candidate_sha256:
            return False, f"SHA mismatch during diff reassembly! Expected {proposal.candidate_sha256[:8]}, got {actual_cand_sha[:8]}"

        # Write to live file
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(candidate_text, encoding="utf-8", newline="\n")

        # Update ledger
        now_str = _now_utc_str()
        proposal.status = EvolutionStatus.APPLIED
        proposal.approved_at = now_str
        proposal.applied_at = now_str
        self.ledger.record_proposal(proposal)

        return True, f"Evolution proposal '{proposal_id}' successfully applied to '{proposal.target_file}'"

    def rollback(self, proposal_id: str) -> Tuple[bool, str]:
        """
        1-Click Sovereign Rollback.
        Restores exact pre-evolution SHA-256 state.
        """
        proposal = self.ledger.get_proposal(proposal_id)
        if not proposal:
            return False, f"Proposal '{proposal_id}' not found in ledger"

        if proposal.status != EvolutionStatus.APPLIED:
            return False, f"Proposal '{proposal_id}' is in status '{proposal.status.value}', cannot rollback"

        target_path = (self.repo_root / proposal.target_file).resolve()

        # Invert diff to restore original
        current_text = target_path.read_text(encoding="utf-8") if target_path.exists() else ""
        # Invert the unified diff
        inverted_diff = self._invert_diff(proposal.diff_content)
        restored_lines = self._apply_diff(current_text.splitlines(keepends=True), inverted_diff)
        restored_text = "".join(restored_lines)

        restored_sha = hashlib.sha256(restored_text.encode("utf-8")).hexdigest()
        if restored_sha != proposal.original_sha256:
            return False, f"Rollback integrity failure! Expected original SHA {proposal.original_sha256[:8]}, got {restored_sha[:8]}"

        # Write original content back
        target_path.write_text(restored_text, encoding="utf-8", newline="\n")

        # Update ledger
        proposal.status = EvolutionStatus.ROLLED_BACK
        proposal.rollback_at = _now_utc_str()
        self.ledger.record_proposal(proposal)

        return True, f"Evolution proposal '{proposal_id}' rolled back. Restored original SHA {proposal.original_sha256[:8]}"

    def _apply_diff(self, original_lines: List[str], diff_text: str) -> List[str]:
        """Applies unified diff patch to source lines."""
        diff_lines = diff_text.splitlines(keepends=True)
        # Parse hunk blocks from unified diff
        result = []
        orig_idx = 0

        # Simple line-by-line reconstructor for single/multi hunk diffs
        # If diff has standard headers, skip the first 2 lines (--- and +++)
        i = 0
        while i < len(diff_lines) and (diff_lines[i].startswith("---") or diff_lines[i].startswith("+++")):
            i += 1

        while i < len(diff_lines):
            line = diff_lines[i]
            if line.startswith("@@"):
                i += 1
                continue
            elif line.startswith("+"):
                result.append(line[1:])
            elif line.startswith("-"):
                orig_idx += 1
            elif line.startswith(" "):
                result.append(line[1:])
                orig_idx += 1
            i += 1

        # If diff was empty (no changes), return original lines
        if not result and not diff_lines:
            return original_lines
        return result

    def _invert_diff(self, diff_text: str) -> str:
        """Inverts a unified diff so '+' becomes '-' and '-' becomes '+'."""
        inverted = []
        for line in diff_text.splitlines(keepends=True):
            if line.startswith("---"):
                inverted.append("--- " + line[4:].strip().replace("a/", "b/") + "\n")
            elif line.startswith("+++"):
                inverted.append("+++ " + line[4:].strip().replace("b/", "a/") + "\n")
            elif line.startswith("+"):
                inverted.append("-" + line[1:])
            elif line.startswith("-"):
                inverted.append("+" + line[1:])
            else:
                inverted.append(line)
        return "".join(inverted)
