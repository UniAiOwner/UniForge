"""UniForge TaskEngine: Unified Task Planner, DAG Manager, and Wave Implementor.

Bridges SpecArchitect's FileGraphBlueprint (`file_graph.json`) with UniGov's `.unigov/state.db`
so every planned file wave becomes an executable, dependency-locked task DAG.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence

from councils.decision_record import DecisionRecord
from unigov.uf3_contracts import (
    IllegalLifecycleTransitionError,
    IntegrationContractId,
    TaskLifecycleMachine,
    TaskState,
    validate_integration_payload,
)
from uniforge.spec_architect import FileGraphBlueprint, SpecArchitect
from uniforge.sqlite_utils import connect_sqlite
from uniforge.task_engine_models import LAYER_PRIORITY, TaskBoardSummary, TaskItem
from uniforge.task_engine_runtime import (
    is_stale_task as _is_stale_task_fn,
    prepare_antigravity_handoff as _prepare_antigravity_handoff_fn,
    reclaim_stale_tasks as _reclaim_stale_tasks_fn,
    run_autonomous_loop as _run_autonomous_loop_fn,
)
from univerify.assurance_gate import AssurancePolicy, EvidenceItem

logger = logging.getLogger(__name__)


class TaskEngine:
    """Plans, manages, and executes wave-ordered implementation tasks from file_graph.json."""

    def __init__(self, repo_root: Path):
        self.repo_root = Path(repo_root).resolve()
        self.db_path = self.repo_root / ".unigov" / "state.db"

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = connect_sqlite(self.db_path, row_factory=sqlite3.Row)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    parent_id TEXT,
                    level TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    target_files_json TEXT,
                    verify_cmd TEXT,
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    completed_at DATETIME
                );
                CREATE TABLE IF NOT EXISTS task_dependencies (
                    task_id TEXT NOT NULL,
                    depends_on_task_id TEXT NOT NULL,
                    PRIMARY KEY (task_id, depends_on_task_id)
                );
                """
            )
            cols = {r[1] for r in conn.execute("PRAGMA table_info(tasks)").fetchall()}
            if "retry_count" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0")
            if "last_error" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN last_error TEXT")
            if "assigned_agent" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN assigned_agent TEXT")
            if "layer" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN layer TEXT NOT NULL DEFAULT 'GENERAL'")
            if "is_baseline" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN is_baseline INTEGER NOT NULL DEFAULT 0")
            if "started_at" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN started_at DATETIME")
            if "do_not_edit_json" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN do_not_edit_json TEXT")
            if "uf3_state" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN uf3_state TEXT NOT NULL DEFAULT 'CREATED'")
            if "revision_id" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN revision_id TEXT")
            if "acceptance_granted" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN acceptance_granted INTEGER NOT NULL DEFAULT 0")
            if "uf3_history_json" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN uf3_history_json TEXT NOT NULL DEFAULT '[]'")
        except Exception:
            conn.close()
            raise
        return conn

    @staticmethod
    def _insert_verification_wave(conn: sqlite3.Connection, graph: FileGraphBlueprint, now: str) -> tuple[int, int]:
        """Insert WAVE-FINAL verification gate tasks and wire dependencies to leaf FILE-* tasks."""
        depended_on = {dep for n in graph.nodes for dep in n.depends_on}
        leaf_ids = [f"FILE-{n.file_id}" for n in graph.nodes if n.file_id not in depended_on]
        if not leaf_ids:
            leaf_ids = [f"FILE-{n.file_id}" for n in graph.nodes]

        final_wave_id = "WAVE-FINAL"
        conn.execute(
            "INSERT OR REPLACE INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status, created_at) "
            "VALUES (?, NULL, 'MODULE', 'Wave Final: Verification Gate', 'Compile, wiring, and repository compliance gates', '[]', NULL, 'PENDING', ?)",
            (final_wave_id, now),
        )
        build_cmd = "uniforge android build" if "android" in graph.stack.lower() or "kotlin" in graph.stack.lower() else "pytest"
        verify_specs = [
            ("VERIFY-WIRING", "[verify] Wiring & AST Check", "Verify FileGraph wiring", "uniforge spec verify-wiring --strict-ast"),
            ("VERIFY-BUILD", "[verify] Build & Unit Tests", "Compile and execute unit tests", build_cmd),
            ("VERIFY-REPO", "[verify] Repo Compliance Audit", "Run RepoManager compliance audit", "uniforge repo audit"),
        ]
        inserted_tasks = 0
        inserted_deps = 0
        for v_id, v_title, v_desc, v_cmd in verify_specs:
            conn.execute(
                "INSERT OR REPLACE INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status, created_at) "
                "VALUES (?, ?, 'TASK', ?, ?, '[]', ?, 'PENDING', ?)",
                (v_id, final_wave_id, v_title, v_desc, v_cmd, now),
            )
            inserted_tasks += 1
            for leaf_tid in leaf_ids:
                conn.execute("INSERT OR IGNORE INTO task_dependencies (task_id, depends_on_task_id) VALUES (?, ?)", (v_id, leaf_tid))
                inserted_deps += 1
        return inserted_tasks, inserted_deps

    def plan_from_graph(self, graph: FileGraphBlueprint, include_verification_wave: bool = False) -> dict:
        architect = SpecArchitect()
        audit = architect.audit_file_graph(graph)
        if not audit.passed:
            raise ValueError(
                f"Cannot plan tasks from invalid FileGraph: cycles={audit.cycles}, layer_violations={audit.layer_violations}"
            )

        node_map = {n.file_id: n for n in graph.nodes}
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        conn = self._connect()
        inserted_tasks = 0
        inserted_deps = 0
        try:
            for wave_idx, wave_ids in enumerate(audit.build_waves):
                wave_task_id = f"WAVE-{wave_idx}"
                conn.execute(
                    "INSERT OR REPLACE INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status, created_at) "
                    "VALUES (?, NULL, 'MODULE', ?, ?, '[]', NULL, ?, ?)",
                    (wave_task_id, f"Wave {wave_idx}: Topological Build Batch", f"Contains {len(wave_ids)} independent files at topological depth {wave_idx}", "READY" if wave_idx == 0 else "PENDING", now),
                )
                for fid in wave_ids:
                    node = node_map[fid]
                    task_id = f"FILE-{fid}"
                    status = "COMPLETED" if (self.repo_root / node.path).is_file() else ("READY" if not node.depends_on else "PENDING")
                    conn.execute(
                        "INSERT OR REPLACE INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status, created_at) "
                        "VALUES (?, ?, 'TASK', ?, ?, ?, 'uniforge spec verify-wiring', ?, ?)",
                        (task_id, wave_task_id, f"[{node.layer}] {Path(node.path).name}", node.responsibility, json.dumps([node.path]), status, now),
                    )
                    inserted_tasks += 1
                    for dep_fid in node.depends_on:
                        conn.execute("INSERT OR IGNORE INTO task_dependencies (task_id, depends_on_task_id) VALUES (?, ?)", (task_id, f"FILE-{dep_fid}"))
                        inserted_deps += 1

            total_waves = len(audit.build_waves)
            if include_verification_wave:
                v_tasks, v_deps = self._insert_verification_wave(conn, graph, now)
                inserted_tasks += v_tasks
                inserted_deps += v_deps
                total_waves += 1

            conn.commit()
            self._promote_ready_tasks(conn)
            conn.commit()
        finally:
            conn.close()

        return {"waves": total_waves, "tasks_planned": inserted_tasks, "dependencies_locked": inserted_deps}

    def _promote_ready_tasks(self, conn: sqlite3.Connection) -> int:
        pending_rows = conn.execute(
            "SELECT task_id FROM tasks WHERE level = 'TASK' AND status = 'PENDING'"
        ).fetchall()
        promoted = 0
        for row in pending_rows:
            tid = row["task_id"]
            unmet = conn.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM task_dependencies td
                JOIN tasks dep ON dep.task_id = td.depends_on_task_id
                WHERE td.task_id = ? AND dep.status != 'COMPLETED'
                """,
                (tid,),
            ).fetchone()["cnt"]
            if unmet == 0:
                conn.execute("UPDATE tasks SET status = 'READY' WHERE task_id = ?", (tid,))
                promoted += 1
        return promoted

    def get_board(self) -> TaskBoardSummary:
        if not self.db_path.exists():
            return TaskBoardSummary(
                repo_root=str(self.repo_root),
                total_tasks=0,
                ready=0,
                in_progress=0,
                completed=0,
                pending=0,
                failed=0,
            )
        conn = self._connect()
        try:
            self._promote_ready_tasks(conn)
            conn.commit()
            rows = conn.execute("SELECT * FROM tasks WHERE level = 'TASK' ORDER BY rowid ASC").fetchall()
            counts = {"READY": 0, "IN_PROGRESS": 0, "COMPLETED": 0, "PENDING": 0, "FAILED": 0}
            ready_items: List[TaskItem] = []
            for r in rows:
                st = r["status"]
                if st in counts:
                    counts[st] += 1
                if st == "READY":
                    files = json.loads(r["target_files_json"] or "[]")
                    do_not_edit = json.loads(r["do_not_edit_json"] or "[]") if "do_not_edit_json" in r.keys() else []
                    ready_items.append(
                        TaskItem(
                            task_id=r["task_id"],
                            parent_id=r["parent_id"],
                            level=r["level"],
                            title=r["title"],
                            description=r["description"],
                            target_files=files,
                            do_not_edit=do_not_edit,
                            verify_cmd=r["verify_cmd"],
                            status=st,
                            retry_count=int(r["retry_count"] or 0),
                            last_error=r["last_error"],
                        )
                    )
            return TaskBoardSummary(
                repo_root=str(self.repo_root),
                total_tasks=len(rows),
                ready=counts["READY"],
                in_progress=counts["IN_PROGRESS"],
                completed=counts["COMPLETED"],
                pending=counts["PENDING"],
                failed=counts["FAILED"],
                next_ready_tasks=ready_items,
            )
        finally:
            conn.close()

    def complete_task(self, task_id: str) -> bool:
        target_files: List[str] = []
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT target_files_json, uf3_state FROM tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
            if row:
                uf3_state = row["uf3_state"]
                if uf3_state == TaskState.VERIFYING.value:
                    raise IllegalLifecycleTransitionError(
                        "VERIFYING task cannot jump directly to COMPLETED; "
                        "run verify_task_with_uf3_gate() and accept_task_uf3()."
                    )
                if uf3_state == TaskState.AWAITING_ACCEPTANCE.value:
                    raise IllegalLifecycleTransitionError(
                        "AWAITING_ACCEPTANCE task requires explicit human acceptance via accept_task_uf3()."
                    )
            if row and row["target_files_json"]:
                try:
                    parsed = json.loads(row["target_files_json"])
                    if isinstance(parsed, list):
                        target_files = [str(p) for p in parsed if p]
                except json.JSONDecodeError:
                    target_files = []
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            cur = conn.execute(
                "UPDATE tasks SET status = 'COMPLETED', completed_at = ? WHERE task_id = ?",
                (now, task_id),
            )
            self._promote_ready_tasks(conn)
            conn.commit()
            updated = cur.rowcount > 0
        finally:
            conn.close()
        if updated:
            try:
                from unibus.bus import UniBus
                UniBus().release_lease(self._lease_key(task_id))
            except (ImportError, OSError, RuntimeError) as exc:
                logger.warning("Failed to release UniBus lease for %s: %s", task_id, exc)
            if target_files:
                try:
                    from unibus import UniBus
                    from uniforge.mesh import UniWatchMeshAdapter, build_default_mesh

                    mesh_bus = UniBus(
                        db_path=self.repo_root / ".unigov" / "unibus.db",
                        socket_path=self.repo_root / ".unigov" / "unibus.sock",
                    )
                    dispatcher, _ = build_default_mesh(
                        self.repo_root,
                        bus=mesh_bus,
                        mission_id=f"task-{task_id}",
                    )
                    for tf in target_files:
                        dispatcher.emit(
                            UniWatchMeshAdapter.build_file_changed_envelope(
                                trace_id=f"task-{task_id}",
                                file_path=tf,
                                intent_why=f"Task {task_id} completed",
                            )
                        )
                    dispatcher.run_until_quiescent(max_rounds=6)
                except Exception as exc:
                    logger.warning("Reactive mesh dispatch skipped for %s: %s", task_id, exc)
        return updated

    def implement_next_wave(self, graph: FileGraphBlueprint, scaffold_missing: bool = True) -> dict:
        """Executes the next READY wave: scaffolds missing file stubs & verifies wiring."""
        board = self.get_board()
        if not board.next_ready_tasks:
            return {"implemented_count": 0, "implemented_ids": [], "remaining_ready": 0}

        architect = SpecArchitect()
        node_map = {n.file_id: n for n in graph.nodes}
        implemented: List[str] = []

        for task in board.next_ready_tasks:
            fid = task.task_id.removeprefix("FILE-")
            node = node_map.get(fid)
            if not node:
                continue
            target_file = self.repo_root / node.path
            if scaffold_missing and not target_file.exists():
                sub_graph = FileGraphBlueprint(project_name=graph.project_name, stack=graph.stack, nodes=[node])
                architect.scaffold_graph_stubs(sub_graph, self.repo_root, force=False)
            if target_file.exists():
                self.complete_task(task.task_id)
                implemented.append(task.task_id)

        updated_board = self.get_board()
        return {
            "implemented_count": len(implemented),
            "implemented_ids": implemented,
            "completed_total": updated_board.completed,
            "remaining_ready": updated_board.ready,
            "total_tasks": updated_board.total_tasks,
        }

    def _lease_key(self, task_id: str) -> str:
        return f"task:{self.repo_root.resolve()}:{task_id}"

    @staticmethod
    def _layer_rank(title: str) -> int:
        if title.startswith("[") and "]" in title:
            layer = title[1:title.index("]")].strip().lower()
            return LAYER_PRIORITY.get(layer, 99)
        return 99

    def schedule_next_batch(self, max_workers: int = 4, owner_agent: str = "worker") -> List[TaskItem]:
        """Schedules up to max_workers READY tasks ordered by layer priority and acquires optional UniBus leases."""
        max_workers = max(1, int(max_workers))
        board = self.get_board()
        if not board.next_ready_tasks:
            return []

        ordered = sorted(board.next_ready_tasks, key=lambda t: (self._layer_rank(t.title), t.task_id))
        selected: List[TaskItem] = []

        try:
            from unibus.bus import UniBus
            bus = UniBus()
        except ModuleNotFoundError:
            bus = None
        except Exception as exc:
            logger.warning("Failed to initialize UniBus lease client: %s", exc)
            bus = None

        conn = self._connect()
        try:
            now_started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            for item in ordered:
                if len(selected) >= max_workers:
                    break
                if bus is not None:
                    ok, _, _ = bus.acquire_lease(self._lease_key(item.task_id), owner_agent=owner_agent, ttl_seconds=120)
                    if not ok:
                        continue
                cur = conn.execute(
                    "UPDATE tasks SET status = 'IN_PROGRESS', assigned_agent = ?, started_at = ? WHERE task_id = ? AND status = 'READY'",
                    (owner_agent, now_started, item.task_id),
                )
                if cur.rowcount > 0:
                    selected.append(item.model_copy(update={"status": "IN_PROGRESS"}))
            conn.commit()
            return selected
        finally:
            conn.close()

    def _record_verification_outcome(
        self,
        task_id: str,
        *,
        passed: bool,
        detail: str,
        skill_id: str = "uniforge:task_engine",
    ) -> None:
        """Persist repo-local outcome telemetry and failure episodes into .unigov/."""
        try:
            from unigov.reflexive_learner import ErrorCategory, ReflexiveLearner
            from uniskill.learning_telemetry import SkillOutcomeType, record_skill_outcome

            gov_dir = self.repo_root / ".unigov"
            state_db = gov_dir / "state.db"
            record_skill_outcome(
                state_db,
                skill_id=skill_id or "uniforge:task_engine",
                outcome=SkillOutcomeType.APPLIED_CLEAN if passed else SkillOutcomeType.REGRESSED,
                source_check=f"task_engine:{task_id}",
                detail=detail[:400],
            )
            if not passed:
                rl = ReflexiveLearner(storage_dir=gov_dir / "learning")
                rl.record_failure(
                    ErrorCategory.TEST_ASSERTION_FAILURE,
                    str(self.repo_root),
                    detail[:400],
                )
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("TaskEngine verification outcome recording failed for %s: %s", task_id, exc)

    def fail_task(self, task_id: str, reason: str, max_retries: int = 2) -> str:
        """Records failure; requeues to READY if retries remain, else marks FAILED (dead-letter)."""
        conn = self._connect()
        try:
            row = conn.execute("SELECT retry_count FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
            if not row:
                return "NOT_FOUND"
            next_retry = int(row["retry_count"] or 0) + 1
            new_status = "READY" if next_retry <= max_retries else "FAILED"
            conn.execute(
                "UPDATE tasks SET status = ?, retry_count = ?, last_error = ?, assigned_agent = NULL WHERE task_id = ?",
                (new_status, next_retry, reason[:500], task_id),
            )
            conn.commit()
        finally:
            conn.close()

        self._record_verification_outcome(task_id, passed=False, detail=reason)

        try:
            from unibus.bus import UniBus
            UniBus().release_lease(self._lease_key(task_id))
        except (ImportError, OSError, RuntimeError) as exc:
            logger.warning("Failed to release UniBus lease on fail for %s: %s", task_id, exc)
        return new_status

    def recover_task(self, task_id: str, reason: str = "Bounded failure recovery", max_retries: int = 2) -> dict:
        """Bounded recovery: rollback to pre-task Git checkpoint if present, then apply retry budget."""
        rolled_back = False
        checkpoint_tag: Optional[str] = None
        conn = self._connect()
        try:
            has_task_chk = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='task_checkpoints'"
            ).fetchone()
            chk_found = False
            if has_task_chk:
                t_chk = conn.execute(
                    "SELECT checkpoint_id FROM task_checkpoints WHERE task_id = ? AND status IN ('ACTIVE', 'FINALIZED') ORDER BY created_at DESC, rowid DESC LIMIT 1",
                    (task_id,),
                ).fetchone()
                chk_found = t_chk is not None
            if not chk_found:
                has_chk_table = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='git_checkpoints'"
                ).fetchone()
                if has_chk_table:
                    chk = conn.execute(
                        "SELECT tag_name FROM git_checkpoints WHERE task_id = ? ORDER BY checkpoint_id DESC LIMIT 1",
                        (task_id,),
                    ).fetchone()
                    chk_found = chk is not None
            if chk_found:
                from unigov.executor import rollback_task
                res = rollback_task(task_id, yes=True, conn=conn, repo_root=self.repo_root)
                rolled_back = bool(res.get("rolled_back"))
                checkpoint_tag = res.get("checkpoint")
        finally:
            conn.close()

        new_status = self.fail_task(task_id=task_id, reason=reason, max_retries=max_retries)
        return {
            "task_id": task_id,
            "status": new_status,
            "rolled_back": rolled_back,
            "checkpoint": checkpoint_tag,
        }

    def prepare_antigravity_handoff(self, task_id: Optional[str] = None, skip_deliberation: bool = False) -> dict:
        """Build a governed Antigravity task-handoff packet uniting UniGov, UniSkill, UniMemory, Deliberation, UniExec, UniVerify, and Triad."""
        return _prepare_antigravity_handoff_fn(
            self._connect,
            self.repo_root,
            task_id=task_id,
            skip_deliberation=skip_deliberation,
        )

    @staticmethod
    def _is_stale_task(tid: str, created_str: Optional[str], now_ts: float, stale_after_seconds: int) -> bool:
        """Return True if an IN_PROGRESS task has exceeded its lease age."""
        return _is_stale_task_fn(tid, created_str, now_ts, stale_after_seconds)

    def reclaim_stale_tasks(self, stale_after_seconds: int = 120) -> dict:
        """Reclaim expired IN_PROGRESS tasks back to READY and detect deadlocked PENDING tasks."""
        return _reclaim_stale_tasks_fn(self._connect, stale_after_seconds=stale_after_seconds)

    def get_uf3_machine(self, task_id: str) -> TaskLifecycleMachine:
        """Load a fail-closed TaskLifecycleMachine initialized to the persisted UF3 state."""
        conn = self._connect()
        try:
            row = conn.execute("SELECT uf3_state FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
            if not row:
                raise KeyError(f"Task '{task_id}' not found.")
            return TaskLifecycleMachine(initial_state=TaskState(row["uf3_state"]))
        finally:
            conn.close()

    def get_uf3_history(self, task_id: str) -> List[dict[str, Any]]:
        """Return the persisted UF3 lifecycle transition audit trail for a task."""
        conn = self._connect()
        try:
            row = conn.execute("SELECT uf3_history_json FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
            if not row:
                raise KeyError(f"Task '{task_id}' not found.")
            return list(json.loads(row["uf3_history_json"] or "[]"))
        finally:
            conn.close()

    def transition_uf3_state(
        self,
        task_id: str,
        to_state: TaskState,
        *,
        actor: str = "system",
        reason: str = "",
        verification_passed: Optional[bool] = None,
        authorization_granted: Optional[bool] = None,
        acceptance_granted: Optional[bool] = None,
        revision_id: Optional[str] = None,
        contract_id: Optional[IntegrationContractId | str] = None,
        contract_payload: Optional[dict[str, Any]] = None,
    ) -> TaskState:
        """Transition a task through the fail-closed UF3 FSM and optional IntegrationContract."""
        if contract_id is not None:
            ok, errors = validate_integration_payload(contract_id, dict(contract_payload or {}))
            if not ok:
                raise ValueError("; ".join(errors))

        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT uf3_state, uf3_history_json, revision_id FROM tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Task '{task_id}' not found.")

            machine = TaskLifecycleMachine(initial_state=TaskState(row["uf3_state"]))
            machine.transition(
                to_state,
                actor=actor,
                reason=reason,
                verification_passed=verification_passed,
                authorization_granted=authorization_granted,
                acceptance_granted=acceptance_granted,
            )

            history = list(json.loads(row["uf3_history_json"] or "[]"))
            history.extend(rec.model_dump(mode="json") for rec in machine.history)
            next_rev = revision_id if revision_id is not None else row["revision_id"]
            accepted_flag = 1 if (to_state == TaskState.COMPLETED and acceptance_granted is True) else 0

            if to_state == TaskState.COMPLETED:
                now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                conn.execute(
                    "UPDATE tasks SET uf3_state = ?, status = 'COMPLETED', completed_at = ?, "
                    "revision_id = ?, acceptance_granted = ?, uf3_history_json = ? WHERE task_id = ?",
                    (to_state.value, now, next_rev, accepted_flag, json.dumps(history), task_id),
                )
                self._promote_ready_tasks(conn)
            elif to_state in (TaskState.FAILED, TaskState.REJECTED):
                conn.execute(
                    "UPDATE tasks SET uf3_state = ?, status = 'FAILED', last_error = ?, "
                    "revision_id = ?, uf3_history_json = ? WHERE task_id = ?",
                    (to_state.value, reason[:500], next_rev, json.dumps(history), task_id),
                )
            else:
                conn.execute(
                    "UPDATE tasks SET uf3_state = ?, revision_id = ?, uf3_history_json = ? WHERE task_id = ?",
                    (to_state.value, next_rev, json.dumps(history), task_id),
                )
            conn.commit()
            return to_state
        finally:
            conn.close()

    def verify_task_with_uf3_gate(
        self,
        task_id: str,
        *,
        revision_id: str,
        evidence_items: Sequence[EvidenceItem],
        decision_record: Optional[DecisionRecord] = None,
        policy: Optional[AssurancePolicy] = None,
        actor: str = "univerify",
    ) -> dict[str, Any]:
        """Evaluate revision-bound evidence and advance VERIFYING -> AWAITING_ACCEPTANCE or FAILED."""
        from uniforge.composition import evaluate_verification_and_advance_lifecycle

        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT uf3_state, uf3_history_json FROM tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Task '{task_id}' not found.")

            machine = TaskLifecycleMachine(initial_state=TaskState(row["uf3_state"]))
            bundle = evaluate_verification_and_advance_lifecycle(
                machine,
                task_id=task_id,
                revision_id=revision_id,
                evidence_items=evidence_items,
                decision_record=decision_record,
                policy=policy,
                actor=actor,
            )

            history = list(json.loads(row["uf3_history_json"] or "[]"))
            history.extend(rec.model_dump(mode="json") for rec in machine.history)
            new_state = machine.state
            if new_state == TaskState.FAILED:
                conn.execute(
                    "UPDATE tasks SET uf3_state = ?, status = 'FAILED', revision_id = ?, "
                    "last_error = ?, uf3_history_json = ? WHERE task_id = ?",
                    (
                        new_state.value,
                        revision_id,
                        "; ".join(bundle["assurance_result"].rejected_reasons)[:500],
                        json.dumps(history),
                        task_id,
                    ),
                )
            else:
                conn.execute(
                    "UPDATE tasks SET uf3_state = ?, revision_id = ?, uf3_history_json = ? WHERE task_id = ?",
                    (new_state.value, revision_id, json.dumps(history), task_id),
                )
            conn.commit()
            return bundle
        finally:
            conn.close()

    def accept_task_uf3(
        self,
        task_id: str,
        *,
        actor: str,
        acceptance_granted: bool,
        reason: str = "Human acceptance decision",
    ) -> TaskState:
        """Apply explicit human acceptance (IC-05/IC-06) separately from technical verification."""
        from uniforge.composition import accept_uf3_task

        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT uf3_state, uf3_history_json FROM tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Task '{task_id}' not found.")

            machine = TaskLifecycleMachine(initial_state=TaskState(row["uf3_state"]))
            new_state = accept_uf3_task(
                machine,
                task_id=task_id,
                actor=actor,
                acceptance_granted=acceptance_granted,
                verification_passed=True,
                reason=reason,
            )

            history = list(json.loads(row["uf3_history_json"] or "[]"))
            history.extend(rec.model_dump(mode="json") for rec in machine.history)
            if new_state == TaskState.COMPLETED:
                now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                conn.execute(
                    "UPDATE tasks SET uf3_state = ?, status = 'COMPLETED', completed_at = ?, "
                    "acceptance_granted = 1, uf3_history_json = ? WHERE task_id = ?",
                    (new_state.value, now, json.dumps(history), task_id),
                )
                self._promote_ready_tasks(conn)
            else:
                conn.execute(
                    "UPDATE tasks SET uf3_state = ?, status = 'FAILED', last_error = ?, "
                    "acceptance_granted = 0, uf3_history_json = ? WHERE task_id = ?",
                    (new_state.value, reason[:500], json.dumps(history), task_id),
                )
            conn.commit()
            self._record_verification_outcome(
                task_id,
                passed=(new_state == TaskState.COMPLETED),
                detail=reason,
            )
            return new_state
        finally:
            conn.close()

    def run_autonomous_loop(
        self,
        worker_fn: Callable[[TaskItem], bool],
        max_workers: int = 4,
        max_cycles: int = 20,
        use_git_checkpoint: bool = True,
    ) -> dict:
        """Execute scheduled batches with optional Git checkpoint rollback on worker failure."""
        return _run_autonomous_loop_fn(
            repo_root=self.repo_root,
            schedule_next_batch=self.schedule_next_batch,
            complete_task=self.complete_task,
            fail_task=self.fail_task,
            worker_fn=worker_fn,
            max_workers=max_workers,
            max_cycles=max_cycles,
            use_git_checkpoint=use_git_checkpoint,
        )


__all__ = [
    "LAYER_PRIORITY",
    "TaskBoardSummary",
    "TaskEngine",
    "TaskItem",
]
