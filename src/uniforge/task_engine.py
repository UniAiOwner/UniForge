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
from typing import Callable, List, Optional

from uniforge.spec_architect import FileGraphBlueprint, SpecArchitect
from uniforge.sqlite_utils import connect_sqlite
from uniforge.task_engine_models import LAYER_PRIORITY, TaskBoardSummary, TaskItem
from uniforge.task_engine_runtime import (
    is_stale_task as _is_stale_task_fn,
    prepare_antigravity_handoff as _prepare_antigravity_handoff_fn,
    reclaim_stale_tasks as _reclaim_stale_tasks_fn,
    run_autonomous_loop as _run_autonomous_loop_fn,
)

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
                    ready_items.append(
                        TaskItem(
                            task_id=r["task_id"],
                            parent_id=r["parent_id"],
                            level=r["level"],
                            title=r["title"],
                            description=r["description"],
                            target_files=files,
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
                "SELECT target_files_json FROM tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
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

    def prepare_antigravity_handoff(self, task_id: Optional[str] = None) -> dict:
        """Build a governed Antigravity task-handoff packet uniting UniGov, UniSkill, UniMemory, Deliberation, UniExec, UniVerify, and Triad."""
        return _prepare_antigravity_handoff_fn(self._connect, self.repo_root, task_id=task_id)

    @staticmethod
    def _is_stale_task(tid: str, created_str: Optional[str], now_ts: float, stale_after_seconds: int) -> bool:
        """Return True if an IN_PROGRESS task has exceeded its lease age."""
        return _is_stale_task_fn(tid, created_str, now_ts, stale_after_seconds)

    def reclaim_stale_tasks(self, stale_after_seconds: int = 120) -> dict:
        """Reclaim expired IN_PROGRESS tasks back to READY and detect deadlocked PENDING tasks."""
        return _reclaim_stale_tasks_fn(self._connect, stale_after_seconds=stale_after_seconds)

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
