"""
Incremental project knowledge synchronization pipeline for ProjectIntelligenceEngine.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import db_transaction, delete_fts_entry
from unimemory.project_intelligence.authority import classify_source_category
from unimemory.project_intelligence.extractor import (
    extract_from_json,
    extract_from_markdown,
    extract_from_source_code,
    parse_frontmatter,
)
from unimemory.project_intelligence.reconciler import KnowledgeReconciler

SUPPORTED_EXTENSIONS = {
    ".md", ".txt", ".json", ".py", ".kt", ".kts", ".rs", ".ts", ".tsx", ".js", ".sql",
}
IGNORED_DIRS = {
    ".git", ".next", ".gradle", ".kotlin", ".uniforge",
    "__pycache__", ".pytest_cache", "node_modules", "build", "dist", ".venv", ".unigov",
    "backups_live_device", "backups_pixel7a_nov",
}
MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_CHUNK_CHARS = 250_000


def chunk_large_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split oversized documents cleanly on Markdown heading or newline boundaries."""
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            split_at = text.rfind("\n## ", start, end)
            if split_at <= start:
                split_at = text.rfind("\n", start, end)
            if split_at > start:
                end = split_at + 1
        chunks.append(text[start:end])
        start = end
    return chunks


def source_id(project_scope: str, rel_path: str) -> str:
    """Compute deterministic source_id for a project-relative path."""
    return f"src-{hashlib.sha256(f'{project_scope}|{rel_path}'.encode('utf-8')).hexdigest()[:16]}"


def _collect_candidate_paths(
    root: Path,
    target_files: list[str] | tuple[str, ...] | None,
) -> tuple[list[Path], set[str]]:
    candidate_paths: list[Path] = []
    missing_target_rel_paths: set[str] = set()
    if target_files is not None:
        for raw_rel in sorted({p.replace("\\", "/").lstrip("./") for p in target_files if p}):
            if any(part in IGNORED_DIRS for part in Path(raw_rel).parts):
                continue
            fpath = root / raw_rel
            if not fpath.exists() and not fpath.is_symlink():
                missing_target_rel_paths.add(raw_rel)
            else:
                candidate_paths.append(fpath)
    else:
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = sorted(
                d for d in dirnames if d not in IGNORED_DIRS and not (Path(dirpath) / d).is_symlink()
            )
            for fname in sorted(filenames):
                candidate_paths.append(Path(dirpath) / fname)
    return candidate_paths, missing_target_rel_paths


def _extract_source_items(
    rel_path: str,
    text: str,
    body: str,
    fm: dict[str, Any],
    source_cat: str,
) -> tuple[list[Any], list[Any]]:
    if rel_path.lower().endswith((".md", ".txt")):
        items, rels = [], []
        for chunk in chunk_large_text(body):
            c_items, c_rels = extract_from_markdown(
                relative_path=rel_path,
                text=chunk,
                frontmatter=fm,
                source_category=source_cat,
            )
            items.extend(c_items)
            rels.extend(c_rels)
        return items, rels
    if rel_path.lower().endswith(".json"):
        return extract_from_json(
            relative_path=rel_path,
            text=text,
            source_category=source_cat,
        )
    items, rels = [], []
    for chunk in chunk_large_text(text):
        c_items, c_rels = extract_from_source_code(
            relative_path=rel_path,
            text=chunk,
        )
        items.extend(c_items)
        rels.extend(c_rels)
    return items, rels


def _retire_deleted_sources(
    conn: sqlite3.Connection,
    project_scope: str,
    now: str,
    target_files: list[str] | tuple[str, ...] | None,
    missing_target_rel_paths: set[str],
    seen_rel_paths: set[str],
) -> int:
    if target_files is not None:
        active_sources = (
            conn.execute(
                f"SELECT source_id, relative_path FROM project_sources WHERE project_scope = ? AND deleted_at IS NULL AND relative_path IN ({','.join('?' for _ in missing_target_rel_paths)})",
                (project_scope, *sorted(missing_target_rel_paths)),
            ).fetchall()
            if missing_target_rel_paths
            else []
        )
    else:
        active_sources = conn.execute(
            "SELECT source_id, relative_path FROM project_sources WHERE project_scope = ? AND deleted_at IS NULL",
            (project_scope,),
        ).fetchall()

    deleted_count = 0
    for srow in active_sources:
        if target_files is not None or srow["relative_path"] not in seen_rel_paths:
            deleted_count += 1
            conn.execute(
                "UPDATE project_sources SET status = 'DELETED', deleted_at = ? WHERE source_id = ?",
                (now, srow["source_id"]),
            )
            pk_rows = conn.execute(
                "SELECT knowledge_id FROM project_knowledge WHERE project_scope = ? AND source_id = ? AND is_current = 1",
                (project_scope, srow["source_id"]),
            ).fetchall()
            for pk in pk_rows:
                conn.execute(
                    "UPDATE project_knowledge SET is_current = 0, valid_to = ?, tx_to = ? WHERE knowledge_id = ?",
                    (now, now, pk["knowledge_id"]),
                )
                delete_fts_entry(conn, doc_id=pk["knowledge_id"], tier_name="project_knowledge")
    return deleted_count


def run_sync_project_knowledge(
    conn: sqlite3.Connection,
    reconciler: KnowledgeReconciler,
    project_path: Path | str,
    project_scope: str = "GLOBAL",
    *,
    fail_at_stage: str | None = None,
    target_files: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """
    Incrementally synchronize project documents and code into UniMemory:
    Discover -> Validate -> Read -> Hash -> Parse -> Extract -> Reconcile -> Persist -> Index -> Verify.
    """
    start_t = time.perf_counter()
    root = Path(project_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Project root does not exist or is not a directory: {project_path}")

    run_id = f"run-{uuid.uuid4().hex[:12]}"
    now = datetime.now(UTC).isoformat()

    with db_transaction(conn, immediate=True):
        conn.execute(
            """
            INSERT INTO project_processing_runs (run_id, project_scope, project_root, status, started_at)
            VALUES (?, ?, ?, 'RUNNING', ?)
            """,
            (run_id, project_scope, str(root), now),
        )

    discovered = 0
    changed = 0
    extracted_total = 0
    conflicts_total = 0
    errors_total = 0
    skipped_unchanged = 0
    deleted_count = 0
    seen_rel_paths: set[str] = set()
    warnings: list[str] = []

    try:
        with db_transaction(conn, immediate=True):
            candidate_paths, missing_target_rel_paths = _collect_candidate_paths(root, target_files)

            for fpath in candidate_paths:
                fname = fpath.name
                rel_path = fpath.relative_to(root).as_posix()

                if fpath.is_symlink():
                    try:
                        resolved = fpath.resolve(strict=True)
                        if root not in resolved.parents and resolved != root:
                            errors_total += 1
                            warnings.append(f"SYMLINK_ESCAPE_DENIED: {rel_path}")
                            continue
                    except OSError:
                        errors_total += 1
                        warnings.append(f"BROKEN_SYMLINK: {rel_path}")
                        continue

                if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    continue
                if fpath.suffix.lower() == ".json" and fname.startswith("real") and "data" in fpath.parts:
                    continue

                discovered += 1
                seen_rel_paths.add(rel_path)

                try:
                    raw_bytes = fpath.read_bytes()
                    text = raw_bytes.decode("utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    errors_total += 1
                    warnings.append(f"READ_ERROR ({rel_path}): {exc}")
                    continue

                content_hash = hashlib.sha256(raw_bytes).hexdigest()
                sid = source_id(project_scope, rel_path)
                existing_src = conn.execute(
                    "SELECT content_hash, deleted_at FROM project_sources WHERE source_id = ?",
                    (sid,),
                ).fetchone()

                if existing_src and existing_src["content_hash"] == content_hash and existing_src["deleted_at"] is None:
                    conn.execute(
                        "UPDATE project_sources SET last_seen_at = ? WHERE source_id = ?",
                        (now, sid),
                    )
                    skipped_unchanged += 1
                    continue

                changed += 1
                fm, body = parse_frontmatter(text) if rel_path.lower().endswith(".md") else ({}, text)
                source_cat = classify_source_category(rel_path, fm)
                src_version = str(fm.get("version", "1.0"))

                conn.execute(
                    """
                    INSERT INTO project_sources (
                        source_id, project_scope, source_type, relative_path, content_hash,
                        source_version, authority_level, parser_version, status, error_message,
                        first_seen_at, last_seen_at, last_processed_at, deleted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, '1.0.0', 'ACTIVE', '', ?, ?, ?, NULL)
                    ON CONFLICT(source_id) DO UPDATE SET
                        source_type = excluded.source_type,
                        content_hash = excluded.content_hash,
                        source_version = excluded.source_version,
                        authority_level = excluded.authority_level,
                        parser_version = excluded.parser_version,
                        status = 'ACTIVE',
                        error_message = '',
                        last_seen_at = excluded.last_seen_at,
                        last_processed_at = excluded.last_processed_at,
                        deleted_at = NULL
                    """,
                    (sid, project_scope, source_cat, rel_path, content_hash, src_version, source_cat, now, now, now),
                )

                prev_ver_row = conn.execute(
                    """
                    SELECT version_id FROM project_source_versions
                    WHERE source_id = ?
                    ORDER BY created_at DESC, rowid DESC
                    LIMIT 1
                    """,
                    (sid,),
                ).fetchone()
                supersedes_vid = prev_ver_row["version_id"] if prev_ver_row else None
                ver_id = f"ver-{hashlib.sha256(f'{sid}:{content_hash}:{now}'.encode()).hexdigest()[:16]}"
                conn.execute(
                    """
                    INSERT INTO project_source_versions (
                        version_id, source_id, project_scope, relative_path, content_hash,
                        source_version, authority_level, parser_version, supersedes_version_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, '1.0.0', ?, ?)
                    """,
                    (ver_id, sid, project_scope, rel_path, content_hash, src_version, source_cat, supersedes_vid, now),
                )

                if fail_at_stage == "after_source_registration":
                    raise RuntimeError("Injected failure after_source_registration")

                try:
                    items, rels = _extract_source_items(rel_path, text, body, fm, source_cat)
                except Exception as exc:
                    errors_total += 1
                    conn.execute(
                        "UPDATE project_sources SET status = 'ERROR', error_message = ? WHERE source_id = ?",
                        (str(exc)[:300], sid),
                    )
                    warnings.append(f"PARSE_ERROR ({rel_path}): {exc}")
                    continue

                if fail_at_stage == "after_parse":
                    raise RuntimeError("Injected failure after_parse")

                rec = reconciler.reconcile_source_knowledge(
                    project_scope=project_scope,
                    source_id=sid,
                    source_category=source_cat,
                    frontmatter=fm,
                    items=items,
                    relations=rels,
                    now_iso=now,
                )
                extracted_total += rec["extracted_count"]
                conflicts_total += rec["conflict_count"]
                warnings.extend(rec["authority_warnings"])

                if fail_at_stage == "before_run_complete":
                    raise RuntimeError("Injected failure before_run_complete")

            deleted_count = _retire_deleted_sources(
                conn,
                project_scope,
                now,
                target_files,
                missing_target_rel_paths,
                seen_rel_paths,
            )

            conn.execute(
                """
                UPDATE project_processing_runs
                SET status = 'COMPLETED', discovered_count = ?, changed_count = ?,
                    extracted_count = ?, conflict_count = ?, error_count = ?, completed_at = ?
                WHERE run_id = ?
                """,
                (discovered, changed, extracted_total, conflicts_total, errors_total, datetime.now(UTC).isoformat(), run_id),
            )
    except Exception as exc:
        with db_transaction(conn, immediate=True):
            conn.execute(
                "UPDATE project_processing_runs SET status = 'FAILED', error_message = ?, completed_at = ? WHERE run_id = ?",
                (str(exc)[:300], datetime.now(UTC).isoformat(), run_id),
            )
        raise

    duration_ms = round((time.perf_counter() - start_t) * 1000.0, 2)
    return {
        "run_id": run_id,
        "project_scope": project_scope,
        "project_root": str(root),
        "discovered": discovered,
        "changed": changed,
        "skipped_unchanged": skipped_unchanged,
        "deleted": deleted_count,
        "extracted": extracted_total,
        "conflicts": conflicts_total,
        "errors": errors_total,
        "warnings": warnings,
        "duration_ms": duration_ms,
    }


__all__ = [
    "IGNORED_DIRS",
    "MAX_CHUNK_CHARS",
    "MAX_SOURCE_BYTES",
    "SUPPORTED_EXTENSIONS",
    "chunk_large_text",
    "run_sync_project_knowledge",
    "source_id",
]
