"""
UPIS Project Registry & Per-Project Intelligence Database Bootstrap.

Manages:
- `<storage_root>/registry/project_registry.db`
- `<storage_root>/registry/global_intelligence.db`
- `<storage_root>/projects/<project_id>/intelligence.db` (physically isolated UM-PIE + UniMemory DB)
"""

from __future__ import annotations

import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator

if TYPE_CHECKING:
    from unimemory.engine import UniMemoryEngine

_VALID_PROJECT_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")


def validate_project_id(project_id: str) -> str:
    """Validate project_id to prevent path traversal or invalid directory names."""
    if not _VALID_PROJECT_ID_RE.match(project_id) or ".." in project_id:
        raise ValueError(
            f"Invalid project_id '{project_id}'. Must match ^[a-zA-Z0-9][a-zA-Z0-9._-]{{0,63}}$ without '..'."
        )
    return project_id


class ProjectRegistry:
    """Authoritative project registry and global cross-project link store."""

    def __init__(self, storage_root: Path | str = ".uniforge", *, read_only: bool = False) -> None:
        self.storage_root = Path(storage_root).resolve()
        self.registry_dir = self.storage_root / "registry"
        self.projects_dir = self.storage_root / "projects"
        self.registry_db_path = self.registry_dir / "project_registry.db"
        self.global_db_path = self.registry_dir / "global_intelligence.db"
        self.read_only = read_only
        if not read_only:
            self._ensure_initialized()

    @contextmanager
    def _connect(self, db_path: Path) -> Iterator[sqlite3.Connection]:
        if self.read_only:
            if not db_path.is_file():
                raise FileNotFoundError(f"Database file does not exist (read-only): {db_path}")
            wal_path = Path(f"{db_path}-wal")
            q_params = "mode=ro" if (wal_path.exists() and wal_path.stat().st_size > 0) else "mode=ro&immutable=1"
            conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?{q_params}", uri=True)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
            finally:
                conn.close()
            return
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            if conn.in_transaction:
                conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        finally:
            conn.close()

    def _ensure_initialized(self) -> None:
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)

        with self._connect(self.registry_db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS registered_projects (
                    project_id TEXT PRIMARY KEY,
                    project_name TEXT NOT NULL,
                    project_root TEXT NOT NULL,
                    intelligence_db_path TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)

        with self._connect(self.global_db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS global_project_links (
                    link_id TEXT PRIMARY KEY,
                    source_project_id TEXT NOT NULL,
                    predicate TEXT NOT NULL,
                    target_project_id TEXT NOT NULL,
                    scope_note TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    created_at TEXT NOT NULL,
                    UNIQUE(source_project_id, predicate, target_project_id)
                );
            """)

    def get_project_db_path(self, project_id: str) -> Path:
        pid = validate_project_id(project_id)
        return self.projects_dir / pid / "intelligence.db"

    def register_project(
        self,
        project_id: str,
        project_root: Path | str,
        project_name: str | None = None,
    ) -> dict[str, Any]:
        """Register a project and bootstrap its physically isolated intelligence.db."""
        pid = validate_project_id(project_id)
        resolved_root = Path(project_root).resolve()
        db_path = self.get_project_db_path(pid)
        db_path.parent.mkdir(parents=True, exist_ok=True)

        # Bootstrap isolated UM-PIE + UniMemory schema in intelligence.db
        from unimemory.engine import UniMemoryEngine

        engine = UniMemoryEngine(db_path=db_path)
        engine.close()

        now = datetime.now(UTC).isoformat()
        name = project_name or pid
        with self._connect(self.registry_db_path) as conn:
            existing = conn.execute(
                "SELECT created_at FROM registered_projects WHERE project_id = ?",
                (pid,),
            ).fetchone()
            created_at = existing["created_at"] if existing else now
            conn.execute(
                """
                INSERT INTO registered_projects (
                    project_id, project_name, project_root, intelligence_db_path, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'ACTIVE', ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    project_name = excluded.project_name,
                    project_root = excluded.project_root,
                    intelligence_db_path = excluded.intelligence_db_path,
                    status = 'ACTIVE',
                    updated_at = excluded.updated_at
                """,
                (pid, name, str(resolved_root), str(db_path), created_at, now),
            )
            conn.commit()

        return {
            "project_id": pid,
            "project_name": name,
            "project_root": str(resolved_root),
            "intelligence_db_path": str(db_path),
            "status": "ACTIVE",
        }

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        pid = validate_project_id(project_id)
        if self.read_only and not self.registry_db_path.is_file():
            return None
        with self._connect(self.registry_db_path) as conn:
            row = conn.execute(
                "SELECT * FROM registered_projects WHERE project_id = ?",
                (pid,),
            ).fetchone()
            return dict(row) if row else None

    def list_projects(self) -> list[dict[str, Any]]:
        if self.read_only and not self.registry_db_path.is_file():
            return []
        with self._connect(self.registry_db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM registered_projects ORDER BY project_id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def _resolve_registered_project_database(self, project_id: str) -> tuple[str, Path]:
        """Resolve and verify the one database path authorized for a project."""
        pid = validate_project_id(project_id)
        record = self.get_project(pid)
        if not record:
            raise KeyError(f"Project '{pid}' is not registered in {self.registry_db_path}")

        project_dir = self.projects_dir / pid
        database_path = project_dir / "intelligence.db"
        registered_path = Path(record["intelligence_db_path"])
        projects_root = self.projects_dir.resolve()

        # Reject symlinks at every mutable boundary, not only at the final DB
        # component. A symlinked project directory otherwise makes both the
        # registered and expected paths resolve to the same external location.
        if (
            self.projects_dir.is_symlink()
            or project_dir.is_symlink()
            or database_path.is_symlink()
            or registered_path.is_symlink()
            or not database_path.is_file()
        ):
            raise PermissionError(
                f"Registered database path for project '{pid}' is outside its isolated scope"
            )

        expected_path = database_path.resolve()
        registered_resolved = registered_path.resolve()
        try:
            expected_path.relative_to(projects_root)
        except ValueError as exc:
            raise PermissionError(
                f"Registered database path for project '{pid}' is outside its isolated scope"
            ) from exc
        if registered_resolved != expected_path:
            raise PermissionError(
                f"Registered database path for project '{pid}' is outside its isolated scope"
            )
        return pid, expected_path

    def open_project_engine(self, project_id: str) -> UniMemoryEngine:
        """Open an engine whose semantic and hybrid retrieval managers are registry-bound."""
        pid, expected_path = self._resolve_registered_project_database(project_id)
        from unimemory.engine import UniMemoryEngine

        engine = UniMemoryEngine(
            db_path=expected_path,
            read_only=self.read_only,
            project_scope=pid,
            expected_database_path=expected_path,
        )
        record = self.get_project(pid)
        if (
            record is None
            or Path(str(record["intelligence_db_path"])).resolve() != expected_path
        ):
            engine.close()
            raise PermissionError(f"Project '{pid}' registration changed while opening its engine")
        engine.project_root = Path(str(record["project_root"])).resolve()
        return engine

    @contextmanager
    def open_project_semantic_manager(self, project_id: str) -> Iterator[Any]:
        """Yield the registry-bound semantic manager for one project database."""
        engine = self.open_project_engine(project_id)
        try:
            yield engine.semantic
        finally:
            engine.close()

    def get_global_intelligence(self, *, min_contributors: int = 3):
        """Return the governed GlobalIntelligenceLayer backed by global_intelligence.db."""
        from unimemory.project_intelligence.global_intelligence import GlobalIntelligenceLayer

        return GlobalIntelligenceLayer(
            self.global_db_path,
            registry=self,
            min_contributors=min_contributors,
            read_only=self.read_only,
        )

    def register_cross_project_link(
        self,
        source_project_id: str,
        predicate: str,
        target_project_id: str,
        scope_note: str = "",
    ) -> str:
        """Record an explicit, governed cross-project relationship in global_intelligence.db."""
        src = validate_project_id(source_project_id)
        tgt = validate_project_id(target_project_id)
        if not self.get_project(src) or not self.get_project(tgt):
            raise KeyError("Both source_project_id and target_project_id must be registered.")
        link_id = f"glink-{uuid.uuid4().hex[:12]}"
        now = datetime.now(UTC).isoformat()
        with self._connect(self.global_db_path) as conn:
            conn.execute(
                """
                INSERT INTO global_project_links (
                    link_id, source_project_id, predicate, target_project_id, scope_note, status, created_at
                ) VALUES (?, ?, ?, ?, ?, 'ACTIVE', ?)
                ON CONFLICT(source_project_id, predicate, target_project_id) DO UPDATE SET
                    scope_note = excluded.scope_note,
                    status = 'ACTIVE'
                """,
                (link_id, src, predicate.strip().upper(), tgt, scope_note, now),
            )
            conn.commit()
        return link_id

    def list_cross_project_links(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect(self.global_db_path) as conn:
            if project_id is not None:
                pid = validate_project_id(project_id)
                rows = conn.execute(
                    """
                    SELECT * FROM global_project_links
                    WHERE source_project_id = ? OR target_project_id = ?
                    ORDER BY created_at ASC
                    """,
                    (pid, pid),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM global_project_links ORDER BY created_at ASC"
                ).fetchall()
            return [dict(r) for r in rows]
