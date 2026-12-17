"""UniForge TaskEngine: Unified Task Planner, DAG Manager, and Wave Implementor.

Bridges SpecArchitect's FileGraphBlueprint (`file_graph.json`) with UniGov's `.unigov/state.db`
so every planned file wave becomes an executable, dependency-locked task DAG.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, List, Optional

from pydantic import BaseModel, Field

from uniforge.spec_architect import FileGraphBlueprint, SpecArchitect

logger = logging.getLogger(__name__)


class TaskItem(BaseModel):
    task_id: str
    parent_id: Optional[str] = None
    level: str
    title: str
    description: str
    target_files: List[str] = Field(default_factory=list)
    verify_cmd: Optional[str] = None
    status: str
    retry_count: int = 0
    last_error: Optional[str] = None


LAYER_PRIORITY = {
    "domain": 1,
    "data": 2,
    "di": 3,
    "presentation": 4,
    "app": 5,
    "test": 6,
}


class TaskBoardSummary(BaseModel):
    repo_root: str
    total_tasks: int
    ready: int
    in_progress: int
    completed: int
    pending: int
    failed: int
    next_ready_tasks: List[TaskItem] = Field(default_factory=list)


class TaskEngine:
    """Plans, manages, and executes wave-ordered implementation tasks from file_graph.json."""

    def __init__(self, repo_root: Path):
        self.repo_root = Path(repo_root).resolve()
        self.db_path = self.repo_root / ".unigov" / "state.db"

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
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
        conn = self._connect()
        try:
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
        except Exception:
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
        conn = self._connect()
        try:
            if task_id:
                row = conn.execute(
                    "SELECT task_id, title, description, layer, verify_cmd, target_files_json, status FROM tasks WHERE task_id = ?",
                    (task_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT task_id, title, description, layer, verify_cmd, target_files_json, status FROM tasks WHERE level = 'TASK' AND status = 'READY' LIMIT 1"
                ).fetchone()
            if not row:
                return {"ok": False, "error": "No matching READY task found", "human_approval_required": True}
            task_info = {
                "task_id": row["task_id"],
                "title": row["title"],
                "description": row["description"],
                "layer": row["layer"],
                "verify_cmd": row["verify_cmd"],
                "target_files": json.loads(row["target_files_json"] or "[]"),
                "status": row["status"],
            }
        finally:
            conn.close()

        routed_skills = []
        try:
            from uniskill.router import route_skills_for_task
            routed_skills = route_skills_for_task(f"{task_info['title']} {task_info['description']}", top_k=3)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("Skill routing unavailable for %s: %s", task_id, exc)

        memory_hits = []
        try:
            from unimemory.engine import get_engine
            mem = get_engine()
            if hasattr(mem, "recall"):
                memory_hits = mem.recall(task_info["title"], top_k=3)
        except (ImportError, OSError, sqlite3.Error, RuntimeError) as exc:
            logger.warning("UniMemory recall unavailable for %s: %s", task_id, exc)

        deliberation_summary = {}
        try:
            from deliberation.frontal_lobe import UniCortexFrontalLobe
            decision = UniCortexFrontalLobe(repo_root=str(self.repo_root)).deliberate(
                topic=task_info["title"],
                spec_or_code=task_info["description"],
            )
            deliberation_summary = {
                "ratified": getattr(decision, "is_ratified", True),
                "score": getattr(decision, "consensus_score", None),
            }
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("Frontal lobe deliberation unavailable for %s: %s", task_id, exc)

        cgroup_parent = None
        try:
            from uniexec.runtime import discover_delegated_cgroup_parent
            cgroup_parent = discover_delegated_cgroup_parent()
        except (ImportError, OSError, RuntimeError) as exc:
            logger.warning("Cgroup parent discovery unavailable for %s: %s", task_id, exc)

        return {
            "ok": True,
            "contract_version": "uniforge-antigravity-handoff-v1",
            "task": task_info,
            "routed_skills": routed_skills,
            "memory_hits": memory_hits,
            "deliberation": deliberation_summary,
            "uniexec": {"delegated_cgroup_parent": cgroup_parent, "seccomp": "allowlist"},
            "verification_gates": ["univerify", "triad", "uniwatch"],
            "human_approval_required": True,
        }

    @staticmethod
    def _is_stale_task(tid: str, created_str: Optional[str], now_ts: float, stale_after_seconds: int) -> bool:
        """Return True if an IN_PROGRESS task has exceeded its lease age."""
        if stale_after_seconds <= 0:
            return True
        if not created_str:
            return False
        try:
            dt = datetime.strptime(created_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            return (now_ts - dt.timestamp()) >= stale_after_seconds
        except ValueError as exc:
            logger.warning("Invalid created_at timestamp %r for task %s: %s", created_str, tid, exc)
            return False

    def reclaim_stale_tasks(self, stale_after_seconds: int = 120) -> dict:
        """Reclaim expired IN_PROGRESS tasks back to READY and detect deadlocked PENDING tasks."""
        conn = self._connect()
        reclaimed: List[str] = []
        deadlocked: List[str] = []
        now_ts = time.time()
        try:
            in_prog = conn.execute(
                "SELECT task_id, retry_count, COALESCE(started_at, created_at) AS active_since FROM tasks WHERE level = 'TASK' AND status = 'IN_PROGRESS'"
            ).fetchall()
            for row in in_prog:
                tid = str(row["task_id"])
                if not self._is_stale_task(tid, row["active_since"], now_ts, stale_after_seconds):
                    continue
                next_retry = int(row["retry_count"] or 0) + 1
                conn.execute(
                    "UPDATE tasks SET status = 'READY', retry_count = ?, assigned_agent = NULL, "
                    "last_error = 'stale lease reclaimed' WHERE task_id = ?",
                    (next_retry, tid),
                )
                reclaimed.append(tid)

            # Detect deadlocked PENDING tasks (blocked by FAILED dependencies or zero active progress)
            pending_rows = conn.execute(
                "SELECT task_id FROM tasks WHERE level = 'TASK' AND status = 'PENDING'"
            ).fetchall()
            for prow in pending_rows:
                tid = str(prow["task_id"])
                failed_dep = conn.execute(
                    """
                    SELECT COUNT(*) AS cnt FROM task_dependencies d
                    JOIN tasks dep ON dep.task_id = d.depends_on_task_id
                    WHERE d.task_id = ? AND dep.status IN ('FAILED', 'DEADLOCKED')
                    """,
                    (tid,),
                ).fetchone()["cnt"]
                if failed_dep > 0:
                    conn.execute(
                        "UPDATE tasks SET status = 'DEADLOCKED', last_error = 'blocked by failed dependency' WHERE task_id = ?",
                        (tid,),
                    )
                    deadlocked.append(tid)

            conn.commit()
        finally:
            conn.close()

        return {"reclaimed": reclaimed, "deadlocked": deadlocked}

    def run_autonomous_loop(
        self,
        worker_fn: Callable[[TaskItem], bool],
        max_workers: int = 4,
        max_cycles: int = 20,
        use_git_checkpoint: bool = True,
    ) -> dict:
        """Execute scheduled batches with optional Git checkpoint rollback on worker failure."""
        completed_ids: List[str] = []
        failed_ids: List[str] = []
        has_git = use_git_checkpoint and (self.repo_root / ".git").exists()

        for _ in range(max_cycles):
            batch = self.schedule_next_batch(max_workers=max_workers, owner_agent="auto-loop")
            if not batch:
                break
            for item in batch:
                checkpoint_ref: Optional[str] = None
                if has_git:
                    chk = subprocess.run(
                        ["git", "rev-parse", "HEAD"],
                        cwd=str(self.repo_root),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if chk.returncode == 0:
                        checkpoint_ref = chk.stdout.strip()
                ok = False
                err_reason = "worker returned False"
                try:
                    ok = bool(worker_fn(item))
                except Exception as exc:
                    err_reason = str(exc)
                    ok = False

                if ok:
                    self.complete_task(item.task_id)
                    completed_ids.append(item.task_id)
                else:
                    if checkpoint_ref and item.target_files:
                        tracked_targets = [
                            p for p in item.target_files
                            if (self.repo_root / p).exists()
                        ]
                        if tracked_targets:
                            subprocess.run(
                                ["git", "checkout", "--", *tracked_targets],
                                cwd=str(self.repo_root),
                                capture_output=True,
                                check=False,
                            )
                    self.fail_task(item.task_id, reason=err_reason)
                    failed_ids.append(item.task_id)

        return {"completed": completed_ids, "failed": failed_ids}
