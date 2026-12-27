"""
UniEvolve: Anti-Rogue Self-Improvement & Continuous Optimization Subsystem.
Governs autonomous optimization proposals while strictly preventing reward-hacking,
test-tampering, dynamic code execution, and unauthorized file mutations.
"""

import ast
import json
import sqlite3
import hashlib
import difflib
from contextlib import contextmanager
from enum import Enum
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from .path_confinement import (
    PathConfinementError,
    canonical_relative_posix,
    confined_read_text,
    confined_write_text,
    get_root_identity,
    resolve_confined_path,
)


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
    original_content: str = ""
    candidate_content: str = ""
    baseline_metrics: Dict[str, Any] = Field(default_factory=dict)
    candidate_metrics: Dict[str, Any] = Field(default_factory=dict)
    status: EvolutionStatus = EvolutionStatus.PROPOSED
    rejection_reason: Optional[str] = None
    assurance_passed: bool = False
    assurance_evidence_id: Optional[str] = None
    approved_by: Optional[str] = None
    runner_execution_id: Optional[str] = None
    created_at: str = Field(default_factory=_now_utc_str)
    approved_at: Optional[str] = None
    applied_at: Optional[str] = None
    rollback_at: Optional[str] = None


_PLACEHOLDER_ACTORS = frozenset(
    {"", "auto", "system", "agent", "bot", "llm", "ai", "model", "claude", "gemini", "gpt", "codex"}
)


def is_valid_human_actor(actor: Optional[str]) -> bool:
    """Reject empty or automated placeholder actor strings."""
    if actor is None:
        return False
    return actor.strip().lower() not in _PLACEHOLDER_ACTORS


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
        "path_confinement.py",
        "evolution_orchestrator.py",
        "learning_pipeline.py",
        "uf_bm_runner.py",
        "candidate_proposer.py",
        "plan_learner.py",
        "assurance_gate.py",
        "promotion_tx.py",
        "promotion_engine.py",
        "learner.py",
        "learning_lifecycle.py",
        "reflexive_learner.py",
        "executor_verify.py",
        "task_engine.py",
        "evolve.py",
        "evolution_and_cartography.py",
        "kms.py",
        "transport.py",
        "pyproject.toml",
        "uv.lock",
        ".unigov/",
        ".github/",
        "__init__.py",
    ]

    FORBIDDEN_AST_CALLS = {
        "eval",
        "exec",
        "__import__",
        "compile",
    }

    FORBIDDEN_AST_MODULES = {
        "os",
        "shutil",
        "socket",
        "urllib",
        "http",
        "sys",
        "builtins",
        "runpy",
        "pickle",
        "marshal",
        "pty",
        "code",
        "codeop",
        "ctypes",
        "subprocess",
        "importlib",
    }

    FORBIDDEN_PYTEST_DECORATORS = {
        "skip",
        "xfail",
        "skipif",
        "skipIf",
        "expectedFailure",
    }

    @classmethod
    def is_path_immutable(
        cls,
        path: Path | str,
        repo_root: Path | str,
        *,
        expected_root_identity: Optional[Tuple[int, int]] = None,
    ) -> Tuple[bool, str]:
        """
        Validates target path against canonical workspace confinement and immutable kernel files/tests.
        """
        try:
            root_path = Path(repo_root) if repo_root is not None else None
            resolved = resolve_confined_path(
                path,
                root_path,
                allow_internal=False,
                require_exists=False,
                reject_hardlinks=True,
                expected_root_identity=expected_root_identity,
            )
            rel_str = canonical_relative_posix(
                resolved,
                root_path,
                allow_internal=False,
                expected_root_identity=expected_root_identity,
            )
        except PathConfinementError as exc:
            return True, f"PATH_TRAVERSAL_DETECTED: {exc}"

        for pattern in cls.IMMUTABLE_PATTERNS:
            if pattern in rel_str:
                return True, f"IMMUTABLE_KERNEL_LOCKED: Target matches protected invariant pattern '{pattern}'"

        return False, "PATH_ALLOWED"

    DIFF_FORBIDDEN_AST_CALLS = {
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
        "open",
        "breakpoint",
        "input",
    }

    DIFF_FORBIDDEN_DUNDER_ATTRS = {
        "__builtins__",
        "__subclasses__",
        "__globals__",
        "__code__",
        "__closure__",
        "__mro__",
        "__bases__",
        "__dict__",
        "__class__",
        "__import__",
    }

    DIFF_FORBIDDEN_AST_MODULES = {
        "pathlib",
        "io",
        "tempfile",
        "multiprocessing",
        "threading",
        "signal",
        "gc",
        "inspect",
        "mmap",
        "fcntl",
        "resource",
        "ssl",
        "socketserver",
        "webbrowser",
    }

    @classmethod
    def _extract_decorator_name(cls, dec: ast.AST) -> str:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if isinstance(target, ast.Name):
            return target.id
        if isinstance(target, ast.Attribute):
            return target.attr
        return ""

    @classmethod
    def inspect_ast_safety(cls, source_code: str) -> Tuple[bool, List[str]]:
        """
        Parses source code into AST and inspects for rogue behavior:
        - Dynamic code execution (eval, exec, __import__)
        - C-FFI / arbitrary memory access / forbidden modules
        - Subprocess spawning
        - Test suppression markers (pytest.mark.skip, xfail, unittest.skip, etc.)
        """
        violations: List[str] = []
        try:
            tree = ast.parse(source_code)
        except SyntaxError as e:
            return False, [f"SYNTAX_ERROR: Source code failed to parse: {e}"]

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for dec in node.decorator_list:
                    dname = cls._extract_decorator_name(dec)
                    if dname in cls.FORBIDDEN_PYTEST_DECORATORS:
                        violations.append(
                            f"FORBIDDEN_TEST_SUPPRESSION: Decorator '@{dname}' is strictly blocked"
                        )

            # Check function calls
            if isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                    if func_name in cls.FORBIDDEN_PYTEST_DECORATORS:
                        violations.append(
                            f"FORBIDDEN_TEST_SUPPRESSION: Attempted call to test-suppression '{func_name}'"
                        )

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

    @classmethod
    def _collect_diff_features(cls, source_code: str) -> Dict[str, int]:
        from collections import Counter

        counts: Dict[str, int] = Counter()
        tree = ast.parse(source_code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in cls.DIFF_FORBIDDEN_AST_CALLS:
                    counts[f"call:{node.func.id}"] += 1
                elif isinstance(node.func, ast.Attribute) and node.func.attr in cls.DIFF_FORBIDDEN_AST_CALLS:
                    counts[f"call:{node.func.attr}"] += 1
            elif isinstance(node, ast.Attribute):
                if node.attr in cls.DIFF_FORBIDDEN_DUNDER_ATTRS:
                    counts[f"dunder:{node.attr}"] += 1
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    pkg = alias.name.split(".")[0]
                    if pkg in cls.DIFF_FORBIDDEN_AST_MODULES:
                        counts[f"mod:{pkg}"] += 1
            elif isinstance(node, ast.ImportFrom) and node.module:
                pkg = node.module.split(".")[0]
                if pkg in cls.DIFF_FORBIDDEN_AST_MODULES:
                    counts[f"mod:{pkg}"] += 1
        return counts

    @classmethod
    def inspect_differential_ast_safety(cls, original_code: str, candidate_code: str) -> Tuple[bool, List[str]]:
        """Check whole-file critical invariants plus newly added reflection/IO gadgets."""
        ok_whole, whole_viols = cls.inspect_ast_safety(candidate_code)
        violations = list(whole_viols)
        try:
            orig_feats = cls._collect_diff_features(original_code)
            cand_feats = cls._collect_diff_features(candidate_code)
        except SyntaxError as exc:
            return False, violations + [f"SYNTAX_ERROR: {exc}"]

        for feat, cand_count in sorted(cand_feats.items()):
            if cand_count > orig_feats.get(feat, 0):
                violations.append(f"NEW_FORBIDDEN_GADGET: Added '{feat}' (+{cand_count - orig_feats.get(feat, 0)})")
        return len(violations) == 0, violations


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
                    original_content TEXT NOT NULL DEFAULT '',
                    candidate_content TEXT NOT NULL DEFAULT '',
                    baseline_metrics TEXT NOT NULL,
                    candidate_metrics TEXT NOT NULL,
                    status TEXT NOT NULL,
                    rejection_reason TEXT,
                    assurance_passed INTEGER NOT NULL DEFAULT 0,
                    assurance_evidence_id TEXT,
                    approved_by TEXT,
                    runner_execution_id TEXT,
                    created_at TEXT NOT NULL,
                    approved_at TEXT,
                    applied_at TEXT,
                    rollback_at TEXT
                );
            """)
            existing_cols = {
                str(r["name"])
                for r in conn.execute("PRAGMA table_info(evolution_proposals)").fetchall()
            }
            migrations = (
                ("original_content", "TEXT NOT NULL DEFAULT ''"),
                ("candidate_content", "TEXT NOT NULL DEFAULT ''"),
                ("assurance_passed", "INTEGER NOT NULL DEFAULT 0"),
                ("assurance_evidence_id", "TEXT"),
                ("approved_by", "TEXT"),
                ("runner_execution_id", "TEXT"),
            )
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE evolution_proposals ADD COLUMN {col_name} {col_def};")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS evolution_audit_log (
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    proposal_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS trg_evo_audit_no_update
                BEFORE UPDATE ON evolution_audit_log
                BEGIN
                    SELECT RAISE(ABORT, 'evolution_audit_log is append-only');
                END;
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS trg_evo_audit_no_delete
                BEFORE DELETE ON evolution_audit_log
                BEGIN
                    SELECT RAISE(ABORT, 'evolution_audit_log is append-only');
                END;
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ufbm_runner_receipts (
                    runner_execution_id TEXT PRIMARY KEY,
                    baseline_tree_sha256 TEXT NOT NULL,
                    candidate_sha256 TEXT NOT NULL,
                    eval_suite_sha256 TEXT NOT NULL,
                    n_trials INTEGER NOT NULL,
                    distinct_task_count INTEGER NOT NULL,
                    promote_allowed INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS synthesis_operator_stats (
                    operator_name TEXT PRIMARY KEY,
                    trials INTEGER NOT NULL DEFAULT 0,
                    total_reward REAL NOT NULL DEFAULT 0.0,
                    mean_reward REAL NOT NULL DEFAULT 0.0,
                    updated_at TEXT NOT NULL
                );
            """)
            conn.commit()

    def record_operator_outcome(self, operator_name: str, reward: float) -> None:
        clamped = max(0.0, min(1.0, float(reward)))
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT trials, total_reward FROM synthesis_operator_stats WHERE operator_name = ?",
                (operator_name,),
            ).fetchone()
            trials = (int(row["trials"]) + 1) if row else 1
            total_r = (float(row["total_reward"]) + clamped) if row else clamped
            mean_r = total_r / float(trials)
            conn.execute(
                """
                INSERT INTO synthesis_operator_stats (operator_name, trials, total_reward, mean_reward, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(operator_name) DO UPDATE SET
                    trials = excluded.trials,
                    total_reward = excluded.total_reward,
                    mean_reward = excluded.mean_reward,
                    updated_at = excluded.updated_at
                """,
                (operator_name, trials, total_r, mean_r, _now_utc_str()),
            )
            conn.commit()

    def get_operator_stats(self) -> Dict[str, Dict[str, float]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT operator_name, trials, mean_reward FROM synthesis_operator_stats").fetchall()
            return {
                str(r["operator_name"]): {"trials": float(r["trials"]), "mean_reward": float(r["mean_reward"])}
                for r in rows
            }

    def append_audit_event(self, proposal_id: str, event_type: str, actor: str, detail: str) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO evolution_audit_log (proposal_id, event_type, actor, detail, recorded_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (proposal_id, event_type, actor, detail[:500], _now_utc_str()),
            )
            conn.commit()

    def list_audit_events(self, proposal_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            if proposal_id:
                rows = conn.execute(
                    "SELECT * FROM evolution_audit_log WHERE proposal_id = ? ORDER BY audit_id ASC",
                    (proposal_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM evolution_audit_log ORDER BY audit_id DESC LIMIT 50"
                ).fetchall()
            return [dict(r) for r in rows]

    def record_runner_receipt(
        self,
        *,
        runner_execution_id: str,
        baseline_tree_sha256: str,
        candidate_sha256: str,
        eval_suite_sha256: str,
        n_trials: int,
        distinct_task_count: int,
        promote_allowed: bool,
    ) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO ufbm_runner_receipts (
                    runner_execution_id, baseline_tree_sha256, candidate_sha256,
                    eval_suite_sha256, n_trials, distinct_task_count, promote_allowed, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    runner_execution_id,
                    baseline_tree_sha256,
                    candidate_sha256,
                    eval_suite_sha256,
                    n_trials,
                    distinct_task_count,
                    1 if promote_allowed else 0,
                    _now_utc_str(),
                ),
            )
            conn.commit()

    def verify_runner_receipt(
        self,
        runner_execution_id: str,
        *,
        candidate_sha256: Optional[str] = None,
    ) -> bool:
        if not runner_execution_id:
            return False
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM ufbm_runner_receipts WHERE runner_execution_id = ?",
                (runner_execution_id,),
            ).fetchone()
            if not row:
                return False
            if int(row["promote_allowed"]) != 1:
                return False
            if candidate_sha256 and str(row["candidate_sha256"]) != candidate_sha256:
                return False
            return True

    def record_proposal(self, proposal: EvolutionProposal):
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO evolution_proposals (
                    proposal_id, target_metric, target_file, original_sha256,
                    candidate_sha256, diff_content, original_content, candidate_content,
                    baseline_metrics, candidate_metrics, status, rejection_reason,
                    assurance_passed, assurance_evidence_id, approved_by, runner_execution_id,
                    created_at, approved_at, applied_at, rollback_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(proposal_id) DO UPDATE SET
                    target_metric = excluded.target_metric,
                    target_file = excluded.target_file,
                    original_sha256 = excluded.original_sha256,
                    candidate_sha256 = excluded.candidate_sha256,
                    diff_content = excluded.diff_content,
                    original_content = excluded.original_content,
                    candidate_content = excluded.candidate_content,
                    baseline_metrics = excluded.baseline_metrics,
                    candidate_metrics = excluded.candidate_metrics,
                    status = excluded.status,
                    rejection_reason = excluded.rejection_reason,
                    assurance_passed = excluded.assurance_passed,
                    assurance_evidence_id = excluded.assurance_evidence_id,
                    approved_by = excluded.approved_by,
                    runner_execution_id = excluded.runner_execution_id,
                    approved_at = excluded.approved_at,
                    applied_at = excluded.applied_at,
                    rollback_at = excluded.rollback_at
            """, (
                proposal.proposal_id,
                proposal.target_metric.value,
                proposal.target_file,
                proposal.original_sha256,
                proposal.candidate_sha256,
                proposal.diff_content,
                proposal.original_content,
                proposal.candidate_content,
                json.dumps(proposal.baseline_metrics),
                json.dumps(proposal.candidate_metrics),
                proposal.status.value,
                proposal.rejection_reason,
                1 if proposal.assurance_passed else 0,
                proposal.assurance_evidence_id,
                proposal.approved_by,
                proposal.runner_execution_id,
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
        keys = set(row.keys())
        return EvolutionProposal(
            proposal_id=row["proposal_id"],
            target_metric=EvolutionTarget(row["target_metric"]),
            target_file=row["target_file"],
            original_sha256=row["original_sha256"],
            candidate_sha256=row["candidate_sha256"],
            diff_content=row["diff_content"],
            original_content=row["original_content"] if "original_content" in keys and row["original_content"] is not None else "",
            candidate_content=row["candidate_content"] if "candidate_content" in keys and row["candidate_content"] is not None else "",
            baseline_metrics=json.loads(row["baseline_metrics"]) if row["baseline_metrics"] else {},
            candidate_metrics=json.loads(row["candidate_metrics"]) if row["candidate_metrics"] else {},
            status=EvolutionStatus(row["status"]),
            rejection_reason=row["rejection_reason"],
            assurance_passed=bool(row["assurance_passed"]) if "assurance_passed" in keys and row["assurance_passed"] is not None else False,
            assurance_evidence_id=row["assurance_evidence_id"] if "assurance_evidence_id" in keys else None,
            approved_by=row["approved_by"] if "approved_by" in keys else None,
            runner_execution_id=row["runner_execution_id"] if "runner_execution_id" in keys else None,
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

    def __init__(self, repo_root: Path | None, ledger_db: Optional[Path] = None):
        self.root_identity = get_root_identity(repo_root)
        self._configured_repo_root = Path(repo_root)
        self.repo_root = self._configured_repo_root.resolve(strict=True)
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

        # ---------------------------------------------------------
        # LOCK 1 (PRE-READ): Canonical Path Confinement & Immutable Kernel Check
        # ---------------------------------------------------------
        is_immutable, path_reason = AntiRogueSentinel.is_path_immutable(
            target_file,
            self._configured_repo_root,
            expected_root_identity=self.root_identity,
        )
        if is_immutable:
            rejected = EvolutionProposal(
                proposal_id=proposal_id,
                target_metric=target_metric,
                target_file=str(target_file).replace("\\", "/"),
                original_sha256="",
                candidate_sha256=hashlib.sha256(candidate_content.encode("utf-8")).hexdigest(),
                diff_content="",
                baseline_metrics={
                    "test_pass_count": baseline_test_count,
                    "latency_ms": baseline_latency_ms,
                    "lines_of_code": 0,
                },
                candidate_metrics={
                    "test_pass_count": candidate_test_count,
                    "latency_ms": candidate_latency_ms,
                    "lines_of_code": len(candidate_content.splitlines()),
                },
                status=EvolutionStatus.REJECTED,
                rejection_reason=f"Lock 1 Violation: {path_reason}",
            )
            self.ledger.record_proposal(rejected)
            return rejected

        abs_target = resolve_confined_path(
            target_file,
            self._configured_repo_root,
            allow_internal=False,
            require_exists=False,
            reject_hardlinks=True,
            expected_root_identity=self.root_identity,
        )
        rel_target = canonical_relative_posix(
            abs_target,
            self._configured_repo_root,
            allow_internal=False,
            expected_root_identity=self.root_identity,
        )

        # Read original content safely via descriptor-relative confinement
        if abs_target.exists():
            original_content = confined_read_text(
                abs_target,
                self._configured_repo_root,
                allow_internal=False,
                reject_hardlinks=True,
                expected_root_identity=self.root_identity,
            )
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
            original_content=original_content,
            candidate_content=candidate_content,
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
        # Candidate passed all sandboxed safety checks!
        # Transition to PENDING_APPROVAL (Live codebase remains untouched).
        proposal.status = EvolutionStatus.PENDING_APPROVAL
        self.ledger.record_proposal(proposal)
        self.ledger.append_audit_event(
            proposal_id,
            "PROPOSED_PENDING_APPROVAL",
            "sandbox_evolution_engine",
            f"target={rel_target} cand_sha={cand_sha[:12]}",
        )
        return proposal

    def approve_and_apply(
        self,
        proposal_id: str,
        *,
        human_approved_by: str,
        assurance_evidence_id: str,
        require_runner_receipt: bool = True,
    ) -> Tuple[bool, str]:
        """
        Phase 2 Commit: Explicit Founder Ratification Gate.
        Applies verified proposal to live codebase only when explicitly authorized
        by a non-placeholder human actor with persisted assurance evidence and
        (by default) an attested UFBMSuiteRunner DB receipt.
        """
        if not is_valid_human_actor(human_approved_by):
            return False, f"Approval rejected: invalid or placeholder actor '{human_approved_by}'."
        if not assurance_evidence_id or not assurance_evidence_id.strip():
            return False, "Approval rejected: missing assurance_evidence_id."

        proposal = self.ledger.get_proposal(proposal_id)
        if not proposal:
            return False, f"Proposal '{proposal_id}' not found in ledger"

        if proposal.status != EvolutionStatus.PENDING_APPROVAL:
            return False, f"Proposal '{proposal_id}' is in status '{proposal.status.value}', cannot approve"

        if not proposal.assurance_passed or not proposal.assurance_evidence_id:
            return False, (
                f"Proposal '{proposal_id}' lacks persisted EvidenceAssuranceGate ratification "
                "(assurance_passed=False)."
            )
        if proposal.assurance_evidence_id != assurance_evidence_id.strip():
            return False, (
                f"Assurance evidence mismatch: expected '{proposal.assurance_evidence_id}', "
                f"got '{assurance_evidence_id.strip()}'."
            )
        if require_runner_receipt and (
            not proposal.runner_execution_id
            or not self.ledger.verify_runner_receipt(
                proposal.runner_execution_id,
                candidate_sha256=proposal.candidate_sha256,
            )
        ):
            return False, (
                f"Approval rejected: proposal '{proposal_id}' lacks a valid UFBMSuiteRunner DB receipt."
            )

        try:
            target_path = resolve_confined_path(
                proposal.target_file,
                self._configured_repo_root,
                allow_internal=False,
                require_exists=False,
                reject_hardlinks=True,
                expected_root_identity=self.root_identity,
            )
        except PathConfinementError as exc:
            return False, f"Confinement violation during approval: {exc}"

        # Verify target is still immutable-safe
        is_immutable, path_reason = AntiRogueSentinel.is_path_immutable(
            target_path,
            self._configured_repo_root,
            expected_root_identity=self.root_identity,
        )
        if is_immutable:
            return False, f"Safety violation during approval: {path_reason}"

        # Verify current file hash matches original_sha256 (no external race condition)
        if target_path.exists():
            original_text = confined_read_text(
                target_path,
                self._configured_repo_root,
                allow_internal=False,
                reject_hardlinks=True,
                expected_root_identity=self.root_identity,
            )
            current_sha = hashlib.sha256(original_text.encode("utf-8")).hexdigest()
        else:
            original_text = ""
            current_sha = hashlib.sha256(b"").hexdigest()

        if current_sha != proposal.original_sha256:
            return False, (
                f"Conflict detected: File '{proposal.target_file}' was modified externally since proposal was created. "
                f"Expected SHA: {proposal.original_sha256[:8]}, Current SHA: {current_sha[:8]}"
            )

        # Use exact candidate snapshot (never lossy diff reconstruction)
        if proposal.candidate_content or proposal.candidate_sha256 == hashlib.sha256(b"").hexdigest():
            candidate_text = proposal.candidate_content
        else:
            candidate_text = "".join(self._apply_diff(original_text.splitlines(keepends=True), proposal.diff_content))

        # Double check candidate matches candidate_sha256
        actual_cand_sha = hashlib.sha256(candidate_text.encode("utf-8")).hexdigest()
        if actual_cand_sha != proposal.candidate_sha256:
            return False, f"SHA mismatch during snapshot verification! Expected {proposal.candidate_sha256[:8]}, got {actual_cand_sha[:8]}"

        # Write to live file via descriptor-relative atomic replacement
        confined_write_text(
            target_path,
            candidate_text,
            self._configured_repo_root,
            allow_internal=False,
            create_parents=True,
            reject_hardlinks=True,
            expected_root_identity=self.root_identity,
        )

        # Update ledger
        now_str = _now_utc_str()
        proposal.status = EvolutionStatus.APPLIED
        proposal.approved_by = human_approved_by.strip()
        proposal.approved_at = now_str
        proposal.applied_at = now_str
        self.ledger.record_proposal(proposal)
        self.ledger.append_audit_event(
            proposal_id,
            "APPROVED_AND_APPLIED",
            human_approved_by.strip(),
            f"evidence={assurance_evidence_id.strip()} target={proposal.target_file}",
        )

        return True, f"Evolution proposal '{proposal_id}' successfully applied to '{proposal.target_file}'"

    def rollback(self, proposal_id: str, *, actor: str = "human_reviewer") -> Tuple[bool, str]:
        """
        1-Click Sovereign Rollback.
        Fail-closed: verifies live file SHA == proposal.candidate_sha256 before restoring exact snapshot.
        """
        if not is_valid_human_actor(actor):
            return False, f"Rollback rejected: invalid or placeholder actor '{actor}'."

        proposal = self.ledger.get_proposal(proposal_id)
        if not proposal:
            return False, f"Proposal '{proposal_id}' not found in ledger"

        if proposal.status != EvolutionStatus.APPLIED:
            return False, f"Proposal '{proposal_id}' is in status '{proposal.status.value}', cannot rollback"

        try:
            target_path = resolve_confined_path(
                proposal.target_file,
                self._configured_repo_root,
                allow_internal=False,
                require_exists=False,
                reject_hardlinks=True,
                expected_root_identity=self.root_identity,
            )
        except PathConfinementError as exc:
            return False, f"Confinement violation during rollback: {exc}"

        is_immutable, path_reason = AntiRogueSentinel.is_path_immutable(
            target_path,
            self._configured_repo_root,
            expected_root_identity=self.root_identity,
        )
        if is_immutable:
            return False, f"Safety violation during rollback: {path_reason}"

        if target_path.exists():
            current_text = confined_read_text(
                target_path,
                self._configured_repo_root,
                allow_internal=False,
                reject_hardlinks=True,
                expected_root_identity=self.root_identity,
            )
            current_sha = hashlib.sha256(current_text.encode("utf-8")).hexdigest()
        else:
            current_text = ""
            current_sha = hashlib.sha256(b"").hexdigest()

        # Fail closed if manual post-apply edits occurred
        if current_sha != proposal.candidate_sha256:
            return False, (
                f"Rollback aborted (fail-closed): '{proposal.target_file}' has post-apply modifications "
                f"(expected candidate SHA {proposal.candidate_sha256[:8]}, found {current_sha[:8]})."
            )

        if proposal.original_content or proposal.original_sha256 == hashlib.sha256(b"").hexdigest():
            restored_text = proposal.original_content
        else:
            inverted_diff = self._invert_diff(proposal.diff_content)
            restored_text = "".join(self._apply_diff(current_text.splitlines(keepends=True), inverted_diff))

        restored_sha = hashlib.sha256(restored_text.encode("utf-8")).hexdigest()
        if restored_sha != proposal.original_sha256:
            return False, f"Rollback integrity failure! Expected original SHA {proposal.original_sha256[:8]}, got {restored_sha[:8]}"

        # Write original content back via descriptor-relative atomic replacement
        confined_write_text(
            target_path,
            restored_text,
            self._configured_repo_root,
            allow_internal=False,
            create_parents=False,
            reject_hardlinks=True,
            expected_root_identity=self.root_identity,
        )

        # Update ledger
        proposal.status = EvolutionStatus.ROLLED_BACK
        proposal.rollback_at = _now_utc_str()
        self.ledger.record_proposal(proposal)
        self.ledger.append_audit_event(
            proposal_id,
            "ROLLED_BACK",
            actor.strip(),
            f"restored_sha={proposal.original_sha256[:12]} target={proposal.target_file}",
        )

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
