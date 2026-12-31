import fcntl
import hashlib
import json
import logging
import os
import shutil
import sqlite3
import stat
from pathlib import Path
from typing import Any, Optional, Tuple

import typer
from rich.console import Console
from .tenancy import TenantContext
from .workspace import resolve_gov_dir

logger = logging.getLogger(__name__)

console = Console()

GLOBAL_UNIGOV_DIR = Path.home() / ".unigov"
REGISTRY_FILE = GLOBAL_UNIGOV_DIR / "registry.json"


class GovernanceDatabaseError(RuntimeError):
    """Raised when opening or querying the governance SQLite database fails closed."""


def get_registry_data() -> dict:
    if not REGISTRY_FILE.exists():
        return {"active_project": None, "active_path": None, "projects": {}}
    try:
        import json
        return json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.debug("Using empty global UniGov registry fallback: %s", exc)
        return {"active_project": None, "active_path": None, "projects": {}}


def save_registry_data(data: dict) -> None:
    try:
        import json
        GLOBAL_UNIGOV_DIR.mkdir(parents=True, exist_ok=True)
        REGISTRY_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError as exc:
        logger.warning("Failed to persist global UniGov registry: %s", exc)


def record_active_project(project_name: str, project_root: Path) -> None:
    if os.environ.get("UNIGOV_DISABLE_GLOBAL_REGISTRY") and REGISTRY_FILE == GLOBAL_UNIGOV_DIR / "registry.json":
        return
    data = get_registry_data()
    abs_path = str(project_root.resolve())
    data["active_project"] = project_name
    data["active_path"] = abs_path
    if "projects" not in data:
        data["projects"] = {}
    data["projects"][project_name] = abs_path
    save_registry_data(data)


_NON_POSIX_FS_TYPES = frozenset({"fuseblk", "ntfs", "ntfs3", "vfat", "exfat", "msdos", "cifs", "smb3"})


def detect_filesystem_type(path: Path) -> str:
    """Return the Linux mount filesystem type for ``path`` (or 'unknown')."""
    mounts_file = Path("/proc/mounts")
    if not mounts_file.is_file():
        return "unknown"
    target = str(Path(path).resolve())
    best_len = -1
    best_fs = "unknown"
    try:
        for line in mounts_file.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            mnt_point = parts[1].replace("\\040", " ")
            fs_type = parts[2]
            if (target == mnt_point or target.startswith(mnt_point.rstrip("/") + "/") or mnt_point == "/") and len(mnt_point) > best_len:
                best_len = len(mnt_point)
                best_fs = fs_type
    except OSError:
        return "unknown"
    return best_fs


def is_non_posix_mount(path: Path) -> bool:
    """True when ``path`` resides on a filesystem that does not enforce POSIX 0o600/0o700 permissions."""
    return detect_filesystem_type(path).lower() in _NON_POSIX_FS_TYPES


def resolve_posix_state_dir(
    project_root: Path,
    *,
    tenant: Optional[TenantContext] = None,
) -> Path:
    """Return a POSIX-permission-enforcing directory (0o700) for governance DBs."""
    abs_root = Path(project_root).resolve()
    if not is_non_posix_mount(abs_root):
        return resolve_gov_dir(abs_root, tenant=tenant)
    hash_input = (
        f"{abs_root}::{tenant.tenant_id}::{tenant.workspace_id}"
        if tenant is not None
        else str(abs_root)
    )
    ws_hash = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()[:16]
    posix_dir = Path.home() / ".local" / "share" / "unigov" / "workspaces" / ws_hash
    posix_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(posix_dir, 0o700)
    return posix_dir


def _wal_safe_sqlite_copy(src_file: Path, dst_file: Path) -> None:
    tmp_file = dst_file.parent / f".{dst_file.name}.{os.getpid()}.tmp"
    src_uri = f"{src_file.resolve().as_uri()}?mode=ro"
    src_conn = sqlite3.connect(src_uri, uri=True, timeout=5.0)
    try:
        dst_conn = sqlite3.connect(tmp_file, timeout=5.0)
        try:
            with dst_conn:
                src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
    finally:
        src_conn.close()
    os.chmod(tmp_file, 0o600)
    os.replace(tmp_file, dst_file)


def migrate_state_to_posix_store(
    project_root: Path,
    *,
    tenant: Optional[TenantContext] = None,
) -> Tuple[bool, Path, str]:
    """WAL-safe migrate state.db and turn_ledger.db from a non-POSIX mount to an ext4 0o700/0o600 store."""
    abs_root = Path(project_root).resolve()
    src_dir = resolve_gov_dir(abs_root, tenant=tenant)
    dst_dir = resolve_posix_state_dir(abs_root, tenant=tenant)
    if src_dir.resolve() == dst_dir.resolve():
        return True, dst_dir, "Workspace already resides on a POSIX-enforcing filesystem."
    lock_path = dst_dir / ".migrate.lock"
    copied: list[str] = []
    with open(lock_path, "a+", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            for name in ("state.db", "turn_ledger.db"):
                src_file = src_dir / name
                if src_file.is_file():
                    dst_file = dst_dir / name
                    if dst_file.is_file():
                        backup = dst_dir / f"{name}.bak"
                        _wal_safe_sqlite_copy(dst_file, backup)
                    _wal_safe_sqlite_copy(src_file, dst_file)
                    copied.append(name)
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
    if not copied:
        return False, dst_dir, f"No governance databases found under {src_dir}."
    return True, dst_dir, f"Migrated {', '.join(copied)} to POSIX 0o700/0o600 store at {dst_dir}."


AG_DIR = Path(".unigov")
DB_PATH = AG_DIR / "state.db"


def init_workspace_folders(project_root: Path = Path(".")) -> Path:
    """Initializes the sovereign .unigov directory tree with dual git-tracked and git-ignored zones."""
    gov_dir = project_root / ".unigov"
    gov_dir.mkdir(parents=True, exist_ok=True)

    # Git-Tracked directories
    (gov_dir / "docs").mkdir(exist_ok=True)
    (gov_dir / "adrs").mkdir(exist_ok=True)
    (gov_dir / "contracts").mkdir(exist_ok=True)
    reports_dir = gov_dir / "reports"
    reports_dir.mkdir(exist_ok=True)
    prune_reports_dir(reports_dir, keep_latest=25)

    # Git-Ignored runtime directories
    (gov_dir / "backups").mkdir(exist_ok=True)
    (gov_dir / "cache").mkdir(exist_ok=True)

    # Auto-generate or idempotently update .unigov/.gitignore
    gitignore_path = gov_dir / ".gitignore"
    required_memory_entries = (
        "project_memory.db",
        "project_memory.db-wal",
        "project_memory.db-shm",
    )
    if not gitignore_path.exists():
        gitignore_content = """# Sovereign Governance Runtime & Cache (Auto-generated by UniGov)
state.db
state.db-wal
state.db-shm
project_memory.db
project_memory.db-wal
project_memory.db-shm
backups/
cache/
*.tmp
"""
        gitignore_path.write_text(gitignore_content, encoding="utf-8")
    else:
        existing_text = gitignore_path.read_text(encoding="utf-8")
        existing_lines = {line.strip() for line in existing_text.splitlines() if line.strip()}
        missing = [entry for entry in required_memory_entries if entry not in existing_lines]
        if missing:
            prefix = "" if (not existing_text or existing_text.endswith("\n")) else "\n"
            gitignore_path.write_text(
                existing_text + prefix + "\n".join(missing) + "\n",
                encoding="utf-8",
            )

    return gov_dir


def prune_reports_dir(reports_dir: Path, keep_latest: int = 25) -> int:
    """Keep only the latest N files in .unigov/reports/ to bound artifact growth."""
    if not reports_dir.is_dir() or keep_latest < 0:
        return 0
    files = sorted(
        (p for p in reports_dir.iterdir() if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for old_file in files[keep_latest:]:
        try:
            old_file.unlink()
            removed += 1
        except OSError as exc:
            logger.warning("Failed to prune old report %s: %s", old_file, exc)
    return removed


def migrate_legacy_store(project_root: Path = Path(".")) -> Tuple[bool, str]:
    """Migrates legacy .antigravity/ directory to modern .unigov/ workspace."""
    legacy_dir = project_root / ".antigravity"
    target_dir = project_root / ".unigov"

    if not legacy_dir.exists():
        return False, "No legacy .antigravity directory found."

    init_workspace_folders(project_root)

    migrated_items = []
    for item in legacy_dir.glob("*"):
        dest = target_dir / item.name
        if item.is_file():
            shutil.copy2(item, dest)
            migrated_items.append(item.name)
        elif item.is_dir():
            if dest.exists():
                for sub in item.glob("*"):
                    shutil.copy2(sub, dest / sub.name)
            else:
                shutil.copytree(item, dest)
            migrated_items.append(f"{item.name}/")

    return True, f"Migrated {len(migrated_items)} items from .antigravity to .unigov: {', '.join(migrated_items)}"


def _resolve_state_db_file(
    project_root: Any = None,
    *,
    tenant: Optional[TenantContext] = None,
) -> Path:
    if AG_DIR != Path(".unigov") and AG_DIR != Path(".antigravity") and tenant is None:
        return DB_PATH
    target_root = Path(project_root or ".")
    if is_non_posix_mount(target_root):
        posix_dir = resolve_posix_state_dir(target_root, tenant=tenant)
        dst_state = posix_dir / "state.db"
        if not dst_state.exists():
            src_dir = resolve_gov_dir(target_root, tenant=tenant)
            if (src_dir / "state.db").is_file() or (src_dir / "turn_ledger.db").is_file():
                migrate_state_to_posix_store(target_root, tenant=tenant)
        return dst_state
    return resolve_gov_dir(target_root, tenant=tenant) / "state.db"


def get_db(
    project_root: Any = None,
    require_init: bool = True,
    *,
    tenant: Optional[TenantContext] = None,
) -> sqlite3.Connection:
    if isinstance(project_root, bool):
        req_init = project_root
        target_root = Path(".")
    elif isinstance(project_root, (str, Path)):
        target_root = Path(project_root)
        req_init = require_init
    else:
        target_root = Path(".")
        req_init = require_init

    db_file = _resolve_state_db_file(target_root, tenant=tenant)
    active_dir = db_file.parent

    if req_init and not db_file.exists():
        console.print("[bold red]Error:[/bold red] Workspace not initialized. Run [cyan]unigov init[/cyan] first.")
        raise typer.Exit(1)

    try:
        active_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("Failed to ensure governance directory %s: %s", active_dir, exc)

    try:
        conn = sqlite3.connect(db_file, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        init_schema(conn)
        if db_file.exists() and not is_non_posix_mount(db_file):
            try:
                if stat.S_IMODE(db_file.stat().st_mode) & 0o077:
                    os.chmod(db_file, 0o600)
            except OSError as exc:
                logger.debug("Skipping chmod 0o600 on %s: %s", db_file, exc)
        return conn
    except sqlite3.OperationalError as exc:
        raise GovernanceDatabaseError(
            f"Failed to open writable governance database at {db_file}: {exc}"
        ) from exc


def get_db_readonly(
    project_root: Any = None,
    *,
    tenant: Optional[TenantContext] = None,
    require_init: bool = True,
) -> sqlite3.Connection:
    """Open state.db in strict read-only WAL mode (no immutable=1 fallback)."""
    db_file = _resolve_state_db_file(project_root, tenant=tenant)
    if require_init and not db_file.exists():
        raise GovernanceDatabaseError(f"Governance database not initialized at {db_file}")

    uri = f"{db_file.resolve().as_uri()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("SELECT name FROM sqlite_master LIMIT 1").fetchall()
        return conn
    except sqlite3.OperationalError as exc:
        raise GovernanceDatabaseError(
            f"Failed to open read-only WAL governance database at {db_file}: {exc}"
        ) from exc


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS project_vision (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        project_name TEXT NOT NULL,
        core_objective TEXT NOT NULL,
        hard_constraints_json TEXT NOT NULL,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS ingested_docs (
        doc_id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_path TEXT UNIQUE NOT NULL,
        file_hash TEXT NOT NULL,
        last_ingested_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS tasks (
        task_id TEXT PRIMARY KEY,
        parent_id TEXT REFERENCES tasks(task_id) ON DELETE CASCADE,
        level TEXT NOT NULL CHECK(level IN ('MILESTONE', 'MODULE', 'TASK')),
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        target_files_json TEXT,
        verify_cmd TEXT,
        status TEXT NOT NULL DEFAULT 'PENDING'
            CHECK(status IN (
                'PENDING',
                'READY',
                'CLAIMED',
                'RUNNING',
                'IN_PROGRESS',
                'VERIFYING',
                'COMPLETED',
                'FAILED',
                'BLOCKED',
                'CANCELLED'
            )),
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        completed_at DATETIME
    );

    CREATE TABLE IF NOT EXISTS task_dependencies (
        task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
        depends_on_task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
        PRIMARY KEY (task_id, depends_on_task_id),
        CHECK (task_id != depends_on_task_id)
    );

    CREATE TABLE IF NOT EXISTS adr_ledger (
        adr_id TEXT PRIMARY KEY,
        module_tag TEXT NOT NULL,
        decision TEXT NOT NULL,
        rationale TEXT NOT NULL,
        rejected_alternatives TEXT,
        status TEXT DEFAULT 'FINALIZED' CHECK(status IN ('FINALIZED', 'PROPOSED', 'DEPRECATED')),
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS audit_logs (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id TEXT REFERENCES tasks(task_id),
        check_type TEXT NOT NULL,
        passed INTEGER NOT NULL CHECK(passed IN (0, 1)),
        output_snippet TEXT,
        checked_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS git_checkpoints (
        checkpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id TEXT NOT NULL REFERENCES tasks(task_id),
        tag_name TEXT UNIQUE NOT NULL,
        commit_hash TEXT NOT NULL,
        had_uncommitted_changes INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS api_usage_logs (
        usage_id INTEGER PRIMARY KEY AUTOINCREMENT,
        command_name TEXT NOT NULL,
        model_name TEXT NOT NULL,
        prompt_tokens INTEGER NOT NULL,
        output_tokens INTEGER NOT NULL,
        estimated_cost_usd REAL NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS invariants (
        invariant_id TEXT PRIMARY KEY,
        layer TEXT NOT NULL,
        title TEXT NOT NULL,
        rule_type TEXT NOT NULL,
        file_patterns_json TEXT NOT NULL,
        params_json TEXT NOT NULL,
        enforcement TEXT NOT NULL CHECK(enforcement IN ('BLOCK_BUILD', 'WARN')),
        source_doc TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS ast_symbols (
        symbol_id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_path TEXT NOT NULL,
        symbol_name TEXT NOT NULL,
        kind TEXT NOT NULL,
        line_no INTEGER NOT NULL,
        signature TEXT,
        pagerank REAL DEFAULT 0.0,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(file_path, symbol_name, kind, line_no)
    );

    CREATE TABLE IF NOT EXISTS ast_edges (
        edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
        caller_symbol TEXT NOT NULL,
        callee_symbol TEXT NOT NULL,
        caller_file TEXT NOT NULL,
        callee_file TEXT,
        relation TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(caller_symbol, callee_symbol, caller_file, relation)
    );

    CREATE TABLE IF NOT EXISTS verification_runs (
        run_id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
        task_revision TEXT NOT NULL,
        command_executed TEXT,
        exit_code INTEGER,
        status TEXT NOT NULL CHECK(status IN (
            'RUNNING',
            'MISSING_COMMAND',
            'INVALID_COMMAND',
            'SANDBOX_UNAVAILABLE',
            'EXECUTION_ERROR',
            'VERIFICATION_FAILED',
            'VERIFICATION_PASSED',
            'STALE_EVIDENCE'
        )),
        passed INTEGER NOT NULL DEFAULT 0 CHECK(passed IN (0, 1)),
        output_sha256 TEXT,
        output_snippet TEXT,
        git_revision_before TEXT,
        git_revision_after TEXT,
        working_tree_sha256_before TEXT,
        working_tree_sha256_after TEXT,
        sandbox_backend TEXT,
        sandbox_profile TEXT,
        command_classification TEXT,
        workspace_sha256 TEXT,
        cgroup_parent TEXT,
        failure_category TEXT,
        started_at TEXT NOT NULL,
        finished_at TEXT
    );

    CREATE INDEX IF NOT EXISTS idx_verification_runs_task_rev
        ON verification_runs(task_id, task_revision, passed);

    CREATE TABLE IF NOT EXISTS task_checkpoints (
        checkpoint_id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE CASCADE,
        task_revision TEXT NOT NULL,
        root_dev INTEGER NOT NULL,
        root_ino INTEGER NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('CREATING', 'ACTIVE', 'FINALIZED', 'ROLLED_BACK', 'ABORTED')),
        created_by TEXT NOT NULL DEFAULT 'system',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        finalized_at DATETIME,
        rolled_back_at DATETIME
    );

    CREATE INDEX IF NOT EXISTS idx_task_checkpoints_task_status
        ON task_checkpoints(task_id, status);

    CREATE TABLE IF NOT EXISTS task_checkpoint_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        checkpoint_id TEXT NOT NULL REFERENCES task_checkpoints(checkpoint_id) ON DELETE CASCADE,
        rel_path TEXT NOT NULL,
        before_exists INTEGER NOT NULL CHECK(before_exists IN (0, 1)),
        before_sha256 TEXT,
        before_content_b64 TEXT,
        after_exists INTEGER CHECK(after_exists IN (0, 1)),
        after_sha256 TEXT,
        UNIQUE(checkpoint_id, rel_path)
    );
    """)

    # Ensure tasks table has modern metadata & state-machine columns
    cols = [r[1] for r in conn.execute("PRAGMA table_info(tasks)").fetchall()]
    if "layer" not in cols:
        conn.execute("ALTER TABLE tasks ADD COLUMN layer TEXT DEFAULT 'LAYER_1_DOMAIN'")
    if "is_baseline" not in cols:
        conn.execute("ALTER TABLE tasks ADD COLUMN is_baseline INTEGER DEFAULT 0")
    if "subsystem" not in cols:
        conn.execute("ALTER TABLE tasks ADD COLUMN subsystem TEXT")
    for col_name, col_def in (
        ("target_files_json", "TEXT"),
        ("verify_cmd", "TEXT"),
        ("created_at", "DATETIME"),
        ("completed_at", "DATETIME"),
        ("state_version", "INTEGER NOT NULL DEFAULT 1"),
        ("claimed_by", "TEXT"),
        ("claimed_at", "DATETIME"),
        ("lease_expires_at", "DATETIME"),
        ("active_checkpoint_id", "TEXT"),
        ("failure_reason", "TEXT"),
        ("updated_at", "DATETIME"),
        ("risk_tier", "TEXT DEFAULT 'MEDIUM'"),
        ("acceptance_criteria_json", "TEXT"),
        ("auto_execute_policy", "TEXT DEFAULT 'SUGGEST_ONLY'"),
    ):
        if col_name not in cols:
            conn.execute(f"ALTER TABLE tasks ADD COLUMN {col_name} {col_def}")

    # Idempotently migrate legacy tasks CHECK constraint to include CLAIMED, RUNNING, CANCELLED
    table_sql_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='tasks'"
    ).fetchone()
    if table_sql_row and "'CLAIMED'" not in (table_sql_row["sql"] or ""):
        conn.commit()
        fk_enabled = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        conn.execute("PRAGMA foreign_keys = OFF;")
        try:
            with conn:
                conn.execute("""
                    CREATE TABLE tasks_ug101_migrated (
                        task_id TEXT PRIMARY KEY,
                        parent_id TEXT REFERENCES tasks_ug101_migrated(task_id) ON DELETE CASCADE,
                        level TEXT NOT NULL CHECK(level IN ('MILESTONE', 'MODULE', 'TASK')),
                        title TEXT NOT NULL,
                        description TEXT NOT NULL,
                        target_files_json TEXT,
                        verify_cmd TEXT,
                        status TEXT NOT NULL DEFAULT 'PENDING'
                            CHECK(status IN (
                                'PENDING',
                                'READY',
                                'CLAIMED',
                                'RUNNING',
                                'IN_PROGRESS',
                                'VERIFYING',
                                'COMPLETED',
                                'FAILED',
                                'BLOCKED',
                                'CANCELLED'
                            )),
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        completed_at DATETIME,
                        layer TEXT DEFAULT 'LAYER_1_DOMAIN',
                        is_baseline INTEGER DEFAULT 0,
                        subsystem TEXT,
                        state_version INTEGER NOT NULL DEFAULT 1,
                        claimed_by TEXT,
                        claimed_at DATETIME,
                        lease_expires_at DATETIME,
                        active_checkpoint_id TEXT,
                        failure_reason TEXT,
                        updated_at DATETIME
                    );
                """)
                conn.execute("""
                    INSERT INTO tasks_ug101_migrated (
                        task_id, parent_id, level, title, description,
                        target_files_json, verify_cmd, status, created_at, completed_at,
                        layer, is_baseline, subsystem, state_version,
                        claimed_by, claimed_at, lease_expires_at,
                        active_checkpoint_id, failure_reason, updated_at
                    )
                    SELECT
                        task_id, parent_id, level, title, description,
                        target_files_json, verify_cmd, status, created_at, completed_at,
                        layer, is_baseline, subsystem, COALESCE(state_version, 1),
                        claimed_by, claimed_at, lease_expires_at,
                        active_checkpoint_id, failure_reason, updated_at
                    FROM tasks;
                """)
                conn.execute("DROP TABLE tasks;")
                conn.execute("ALTER TABLE tasks_ug101_migrated RENAME TO tasks;")
        finally:
            if fk_enabled:
                conn.execute("PRAGMA foreign_keys = ON;")

    vr_cols = [r[1] for r in conn.execute("PRAGMA table_info(verification_runs)").fetchall()]
    for col_name, col_type in (
        ("sandbox_backend", "TEXT"),
        ("sandbox_profile", "TEXT"),
        ("command_classification", "TEXT"),
        ("workspace_sha256", "TEXT"),
        ("cgroup_parent", "TEXT"),
        ("failure_category", "TEXT"),
    ):
        if col_name not in vr_cols:
            conn.execute(f"ALTER TABLE verification_runs ADD COLUMN {col_name} {col_type}")

    conn.commit()


def update_task_metadata(
    conn: sqlite3.Connection,
    task_id: str,
    *,
    verify_cmd: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    target_files: Optional[list[str]] = None,
    reason: str = "Explicit task metadata correction",
) -> dict:
    """Update task metadata with an immutable audit_logs entry; never alters status or history."""
    row = conn.execute(
        "SELECT task_id, title, description, target_files_json, verify_cmd, status FROM tasks WHERE task_id = ?",
        (task_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Task '{task_id}' not found in DAG")

    changes: dict = {}
    updates: list[str] = []
    params: list = []

    if verify_cmd is not None:
        changes["verify_cmd"] = {"old": row["verify_cmd"], "new": verify_cmd}
        updates.append("verify_cmd = ?")
        params.append(verify_cmd)
    if title is not None:
        changes["title"] = {"old": row["title"], "new": title}
        updates.append("title = ?")
        params.append(title)
    if description is not None:
        changes["description"] = {"old": row["description"], "new": description}
        updates.append("description = ?")
        params.append(description)
    if target_files is not None:
        new_json = json.dumps(target_files)
        changes["target_files_json"] = {"old": row["target_files_json"], "new": new_json}
        updates.append("target_files_json = ?")
        params.append(new_json)

    if not updates:
        raise ValueError("At least one metadata field (--verify-cmd, --title, --description, --target-file) must be provided")

    import json as _json

    params.append(task_id)
    with conn:
        conn.execute(
            f"UPDATE tasks SET {', '.join(updates)}, state_version = COALESCE(state_version, 1) + 1, updated_at = CURRENT_TIMESTAMP WHERE task_id = ?",
            params,
        )
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
            (task_id, "METADATA_UPDATE", 1, _json.dumps({"reason": reason, "changes": changes})),
        )

    return {"task_id": task_id, "status": row["status"], "reason": reason, "changes": changes}


def compute_task_revision(task_row: Any) -> str:
    """Compute canonical SHA-256 digest of a task's specification fields."""
    payload = {
        "task_id": task_row["task_id"],
        "title": task_row["title"],
        "description": task_row["description"],
        "target_files_json": task_row["target_files_json"] or "[]",
        "verify_cmd": task_row["verify_cmd"] or "",
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
