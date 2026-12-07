"""
UniMemory Tier 4: Codebase Symbols & AST Map (Zero-Guess VFS)
=============================================================
Provides sub-millisecond symbol lookup across all projects,
eliminating file-path hallucination and ad-hoc searches.
Uses real Python AST parsing + incremental SHA-256 file caching.
"""

import ast
import hashlib
import os
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import get_db_connection
from unimemory.models import SymbolItem

# Regex patterns for non-Python languages (Kotlin, Rust, JS/TS, SQL)
SYMBOL_PATTERNS = {
    "composable": re.compile(r"@Composable\s+fun\s+([A-Za-z0-9_]+)"),
    "entity": re.compile(r"@Entity(?:\([^)]*\))?\s+(?:data\s+)?class\s+([A-Za-z0-9_]+)"),
    "class": re.compile(r"\b(?:class|interface|data\s+class|sealed\s+class|enum\s+class)\s+([A-Za-z0-9_]+)"),
    "function": re.compile(r"\b(?:fun|def|fn|async\s+def)\s+([A-Za-z0-9_]+)"),
}


def _extract_python_ast_symbols(content: str) -> list[tuple[str, str, int, str]] | None:
    """Extracts (symbol_name, symbol_type, line_number, summary) using Python AST."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return None

    symbols: list[tuple[str, str, int, str]] = []
    lines = content.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            doc = ast.get_docstring(node) or ""
            summary = doc.splitlines()[0].strip() if doc else (lines[node.lineno - 1].strip() if node.lineno <= len(lines) else "")
            symbols.append((node.name, "class", node.lineno, summary[:200]))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node) or ""
            summary = doc.splitlines()[0].strip() if doc else (lines[node.lineno - 1].strip() if node.lineno <= len(lines) else "")
            symbols.append((node.name, "function", node.lineno, summary[:200]))
    return symbols


class CodebaseVFSManager:

    def __init__(self, db_conn: sqlite3.Connection | None = None):
        self._conn = db_conn

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return get_db_connection()

    @staticmethod
    def _ensure_hash_table(conn: sqlite3.Connection) -> None:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS vfs_file_hashes (
                project TEXT NOT NULL,
                rel_path TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                PRIMARY KEY (project, rel_path)
            );
        """)

    def index_project(
        self,
        project_name: str,
        project_path: Path,
        max_files: int = 2000
    ) -> dict[str, Any]:
        """Incrementally indexes source code symbols across a project root into SQLite VFS."""
        p_path = Path(project_path)
        if not p_path.exists():
            return {"status": "ERROR", "error": f"Path does not exist: {project_path}"}

        conn = self._get_conn()
        self._ensure_hash_table(conn)
        cur = conn.cursor()

        valid_extensions = {".kt", ".py", ".rs", ".ts", ".js", ".sql"}
        ignore_dirs = {".git", ".gradle", "build", "node_modules", ".idea", ".unigov", "__pycache__", "dist", ".venv", "venv"}

        existing_hashes = {
            r["rel_path"]: r["sha256"]
            for r in cur.execute(
                "SELECT rel_path, sha256 FROM vfs_file_hashes WHERE project = ?",
                (project_name,),
            ).fetchall()
        }
        seen_paths = set()

        total_files = 0
        symbols_indexed = 0
        skipped_unchanged = 0
        truncated = False
        pruned_files = 0
        generation_id = hashlib.sha256(f"{project_name}:{datetime.now(UTC).isoformat()}".encode()).hexdigest()[:16]
        now_str = datetime.now(UTC).isoformat()

        cur.execute(
            """
            INSERT OR REPLACE INTO vfs_scan_generations (
                generation_id, project, root_path, status, files_seen, max_files_limit, truncated, started_at
            ) VALUES (?, ?, ?, 'RUNNING', 0, ?, 0, ?)
            """,
            (generation_id, project_name, str(p_path.resolve()), max_files, now_str),
        )

        for root, dirs, files in os.walk(str(p_path)):
            dirs[:] = sorted(d for d in dirs if d not in ignore_dirs)
            for file in sorted(files):
                ext = os.path.splitext(file)[1].lower()
                if ext not in valid_extensions:
                    continue

                if total_files >= max_files:
                    truncated = True
                    break

                full_path = Path(root) / file
                rel_path = str(full_path.relative_to(p_path)).replace("\\", "/")
                seen_paths.add(rel_path)
                total_files += 1

                try:
                    raw_bytes = full_path.read_bytes()
                    content = raw_bytes.decode("utf-8", errors="ignore")
                except OSError:
                    continue

                file_sha = hashlib.sha256(raw_bytes).hexdigest()
                if existing_hashes.get(rel_path) == file_sha:
                    skipped_unchanged += 1
                    continue

                # Remove old symbols & FTS entries for this modified file only
                cur.execute(
                    "DELETE FROM codebase_symbols_vfs WHERE project = ? AND file_path = ?",
                    (project_name, rel_path),
                )
                cur.execute(
                    "DELETE FROM memory_fts WHERE tier_name = 'symbol' AND project = ? AND doc_id LIKE ?",
                    (project_name, f"sym_{project_name}_{rel_path}_%"),
                )

                extracted: list[tuple[str, str, int, str]] = []
                if ext == ".py":
                    ast_syms = _extract_python_ast_symbols(content)
                    if ast_syms is not None:
                        extracted = ast_syms

                if not extracted and ext != ".py":
                    lines = content.splitlines()
                    pending_annotation = None
                    for line_idx, line in enumerate(lines):
                        trimmed = line.strip()
                        if not trimmed or trimmed.startswith(("//", "#", "/*", "*")):
                            continue
                        if trimmed.startswith("@Composable"):
                            pending_annotation = "composable"
                        elif trimmed.startswith("@Entity"):
                            pending_annotation = "entity"

                        matched_sym = False
                        for sym_type, regex in SYMBOL_PATTERNS.items():
                            m = regex.search(trimmed)
                            if m:
                                actual_type = sym_type
                                if sym_type == "function" and pending_annotation == "composable":
                                    actual_type = "composable"
                                elif sym_type == "class" and pending_annotation == "entity":
                                    actual_type = "entity"
                                extracted.append((m.group(1), actual_type, line_idx + 1, trimmed[:200]))
                                matched_sym = True
                                pending_annotation = None
                                break
                        if not matched_sym and not trimmed.startswith("@"):
                            pending_annotation = None

                for sym_name, actual_type, line_no, summary in extracted:
                    sym_hash = hashlib.md5(f"{rel_path}:{line_no}:{sym_name}".encode()).hexdigest()[:8]
                    cur.execute("""
                        INSERT OR IGNORE INTO codebase_symbols_vfs (
                            project, symbol_name, symbol_type, file_path, line_number, doc_summary, symbol_hash, indexed_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        project_name, sym_name, actual_type, rel_path, line_no, summary, sym_hash, now_str
                    ))

                    doc_id = f"sym_{project_name}_{rel_path}_{sym_name}_{line_no}"
                    content_text = f"{actual_type} {sym_name} in {rel_path} : {summary}"
                    cur.execute("""
                        INSERT INTO memory_fts (doc_id, tier_name, entity_key, content_text, project)
                        VALUES (?, 'symbol', ?, ?, ?)
                    """, (doc_id, sym_name, content_text, project_name))
                    symbols_indexed += 1

                cur.execute("""
                    INSERT OR REPLACE INTO vfs_file_hashes (project, rel_path, sha256)
                    VALUES (?, ?, ?)
                """, (project_name, rel_path, file_sha))

            if truncated:
                break

        # Safe pruning rule: NEVER prune deleted files when a scan was truncated by max_files
        if not truncated:
            deleted_paths = [p for p in existing_hashes if p not in seen_paths]
            for dp in deleted_paths:
                cur.execute("DELETE FROM codebase_symbols_vfs WHERE project = ? AND file_path = ?", (project_name, dp))
                cur.execute("DELETE FROM memory_fts WHERE tier_name = 'symbol' AND project = ? AND doc_id LIKE ?", (project_name, f"sym_{project_name}_{dp}_%"))
                cur.execute("DELETE FROM vfs_file_hashes WHERE project = ? AND rel_path = ?", (project_name, dp))
                pruned_files += 1

        finished_at = datetime.now(UTC).isoformat()
        cur.execute(
            """
            UPDATE vfs_scan_generations
            SET status = ?, files_seen = ?, truncated = ?, finished_at = ?
            WHERE generation_id = ?
            """,
            ("TRUNCATED" if truncated else "COMPLETE", total_files, 1 if truncated else 0, finished_at, generation_id),
        )

        conn.commit()
        return {
            "status": "SUCCESS",
            "project": project_name,
            "generation_id": generation_id,
            "truncated": truncated,
            "pruned_files": pruned_files,
            "files_scanned": total_files,
            "skipped_unchanged": skipped_unchanged,
            "symbols_indexed": symbols_indexed
        }

    def get_symbols_by_doc_ids(self, doc_ids: list[str], project: str | None = None, limit: int = 10) -> list[SymbolItem]:
        """Resolves FTS5 symbol doc_ids back into SymbolItem records."""
        if not doc_ids:
            return []
        conn = self._get_conn()
        cur = conn.cursor()
        # doc_id format: sym_{project}_{rel_path}_{sym_name}_{line_no}
        results: list[SymbolItem] = []
        seen = set()
        for did in doc_ids:
            if not did.startswith("sym_"):
                continue
            parts = did.rsplit("_", 2)
            if len(parts) < 3:
                continue
            sym_name = parts[1]
            try:
                line_no = int(parts[2])
            except ValueError:
                continue
            sql = """
                SELECT project, symbol_name, symbol_type, file_path, line_number, doc_summary, symbol_hash
                FROM codebase_symbols_vfs
                WHERE symbol_name = ? AND line_number = ?
            """
            params: list[Any] = [sym_name, line_no]
            if project:
                sql += " AND project = ?"
                params.append(project)
            for r in cur.execute(sql, params).fetchall():
                key = (r["project"], r["file_path"], r["symbol_name"], r["line_number"])
                if key in seen:
                    continue
                seen.add(key)
                results.append(SymbolItem(
                    project=r["project"],
                    symbol_name=r["symbol_name"],
                    symbol_type=r["symbol_type"],
                    file_path=r["file_path"],
                    line_number=r["line_number"],
                    doc_summary=r["doc_summary"] or "",
                    symbol_hash=r["symbol_hash"] or ""
                ))
                if len(results) >= limit:
                    return results
        return results

    def search_symbols(
        self,
        query: str,
        project: str | None = None,
        limit: int = 10
    ) -> list[SymbolItem]:
        """Sub-millisecond multi-token lookup for classes, composables, or functions."""
        conn = self._get_conn()
        cur = conn.cursor()

        tokens = [t for t in re.findall(r"[A-Za-z0-9_]+", query) if len(t) >= 2][:6]
        if not tokens:
            return []

        like_clauses = " OR ".join("symbol_name LIKE ?" for _ in tokens)
        sql = f"""
            SELECT project, symbol_name, symbol_type, file_path, line_number, doc_summary, symbol_hash
            FROM codebase_symbols_vfs
            WHERE ({like_clauses})
        """
        params: list[Any] = [f"%{t}%" for t in tokens]
        if project:
            sql += " AND project = ?"
            params.append(project)

        sql += " ORDER BY CASE WHEN symbol_name = ? THEN 0 ELSE 1 END, line_number ASC LIMIT ?"
        params.extend([tokens[0], limit])

        cur.execute(sql, params)
        rows = cur.fetchall()

        return [
            SymbolItem(
                project=r["project"],
                symbol_name=r["symbol_name"],
                symbol_type=r["symbol_type"],
                file_path=r["file_path"],
                line_number=r["line_number"],
                doc_summary=r["doc_summary"] or "",
                symbol_hash=r["symbol_hash"] or ""
            )
            for r in rows
        ]
