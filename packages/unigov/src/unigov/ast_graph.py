"""UniGov Ground-Truth AST Graph, Tree-Sitter RepoMap & 2-3 Step Blast-Radius Engine.

Inspired by Aider's Tree-Sitter RepoMap and Judea Pearl's Causal Hierarchy,
providing deterministic symbol indexing, PageRank centrality ranking,
and multi-step blast-radius impact analysis for Python, Kotlin, TypeScript, and Java.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from rich.console import Console

from .ast_graph_parsers import (
    HAS_TREE_SITTER,
    BlastRadiusReport,
    ProjectASTGraph,
    SymbolEdge,
    SymbolTag,
    parse_kotlin_java_file,
    parse_python_file,
    parse_typescript_javascript_file,
    ts_python_parser,
)
from .context_bundler import calculate_token_budget, estimate_token_count

__all__ = [
    "HAS_TREE_SITTER",
    "BlastRadiusReport",
    "ProjectASTGraph",
    "SymbolEdge",
    "SymbolTag",
    "build_project_ast_graph",
    "calculate_blast_radius",
    "generate_repomap",
    "parse_kotlin_java_file",
    "parse_python_file",
    "parse_typescript_javascript_file",
    "ts_python_parser",
]

logger = logging.getLogger(__name__)
console = Console()


def _open_ast_cache(cache_db: Path) -> Optional[sqlite3.Connection]:
    """Open or initialize the incremental SHA-256 AST cache database."""
    try:
        cache_db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(cache_db), timeout=5.0)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS file_ast_cache (
                rel_path TEXT PRIMARY KEY,
                sha256 TEXT NOT NULL,
                symbols_json TEXT NOT NULL,
                edges_json TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        return conn
    except sqlite3.Error:
        return None


def build_project_ast_graph(project_root: Path) -> ProjectASTGraph:
    """Builds the complete AST symbol and caller graph across supported languages using .unigov/ast_cache.db."""
    graph = ProjectASTGraph(project_root)
    root = Path(project_root).resolve()

    ignore_dirs = {".git", ".unigov", "node_modules", "build", ".gradle", "__pycache__", "dist", ".idea"}
    supported_exts = (".py", ".kt", ".java", ".ts", ".tsx", ".js", ".jsx")

    cache_conn = _open_ast_cache(root / ".unigov" / "ast_cache.db")
    cached: Dict[str, Tuple[str, str, str]] = {}
    if cache_conn is not None:
        try:
            for row in cache_conn.execute("SELECT rel_path, sha256, symbols_json, edges_json FROM file_ast_cache"):
                cached[row[0]] = (row[1], row[2], row[3])
        except sqlite3.Error:
            cached = {}

    seen_paths: Set[str] = set()
    updates: List[Tuple[str, str, str, str]] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in ignore_dirs and not d.startswith(".")]
        for f in filenames:
            if not f.endswith(supported_exts):
                continue
            file_path = Path(dirpath) / f
            rel_path = str(file_path.relative_to(root))
            seen_paths.add(rel_path)

            try:
                file_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
            except OSError:
                file_hash = ""

            syms: List[SymbolTag] = []
            edgs: List[SymbolEdge] = []

            if file_hash and rel_path in cached and cached[rel_path][0] == file_hash:
                try:
                    syms = [SymbolTag(**s) for s in json.loads(cached[rel_path][1])]
                    edgs = [SymbolEdge(**e) for e in json.loads(cached[rel_path][2])]
                except (ValueError, TypeError):
                    syms, edgs = [], []
                    file_hash = ""

            if not (file_hash and rel_path in cached and cached[rel_path][0] == file_hash):
                if f.endswith(".py"):
                    syms, edgs = parse_python_file(file_path, rel_path)
                elif f.endswith((".kt", ".java")):
                    syms, edgs = parse_kotlin_java_file(file_path, rel_path)
                elif f.endswith((".ts", ".tsx", ".js", ".jsx")):
                    syms, edgs = parse_typescript_javascript_file(file_path, rel_path)

                if cache_conn is not None and file_hash:
                    updates.append(
                        (
                            rel_path,
                            file_hash,
                            json.dumps([s.to_dict() for s in syms]),
                            json.dumps([e.to_dict() for e in edgs]),
                        )
                    )

            for s in syms:
                graph.add_symbol(s)
            for e in edgs:
                graph.add_edge(e)

    if cache_conn is not None:
        try:
            stale_paths = [(p,) for p in set(cached.keys()) - seen_paths]
            with cache_conn:
                if stale_paths:
                    cache_conn.executemany("DELETE FROM file_ast_cache WHERE rel_path = ?", stale_paths)
                if updates:
                    cache_conn.executemany(
                        "INSERT OR REPLACE INTO file_ast_cache (rel_path, sha256, symbols_json, edges_json) VALUES (?, ?, ?, ?)",
                        updates,
                    )
        except sqlite3.Error as exc:
            logger.warning("AST graph cache update skipped: %s", exc)
        finally:
            cache_conn.close()

    for e in graph.edges:
        if not e.callee_file and e.callee_symbol in graph.symbol_to_file:
            e.callee_file = graph.symbol_to_file[e.callee_symbol]

    graph.compute_pagerank()
    return graph


def calculate_blast_radius(
    project_root: Path,
    target_path: str,
    target_symbol: Optional[str] = None,
    max_depth: int = 3,
) -> BlastRadiusReport:
    """Computes 2-3 step upstream (dependents) & downstream (dependencies) blast-radius for a target file or symbol."""
    graph = build_project_ast_graph(project_root)

    normalized_target = str(Path(target_path).as_posix())
    if normalized_target.startswith("./"):
        normalized_target = normalized_target[2:]

    start_symbols: List[str] = []
    if target_symbol:
        start_symbols.append(target_symbol)
    else:
        for sym_tag in graph.symbols.values():
            if sym_tag.file_path == normalized_target or sym_tag.file_path.endswith(normalized_target):
                start_symbols.append(sym_tag.name)

    upstream_visited: Set[str] = set()
    downstream_visited: Set[str] = set()
    impacted_files: Set[str] = set()

    upstream_list: List[Dict[str, Any]] = []
    downstream_list: List[Dict[str, Any]] = []

    queue = deque([(s, 1) for s in start_symbols])
    while queue:
        curr, depth = queue.popleft()
        if depth > max_depth or curr in upstream_visited:
            continue
        upstream_visited.add(curr)

        callers = graph.reverse_graph.get(curr, set())
        for caller in callers:
            caller_file = graph.symbol_to_file.get(caller, "unknown")
            if caller_file != "unknown":
                impacted_files.add(caller_file)
            upstream_list.append({
                "symbol": caller,
                "file_path": caller_file,
                "depth": depth,
                "calls": curr,
            })
            if depth < max_depth:
                queue.append((caller, depth + 1))

    queue = deque([(s, 1) for s in start_symbols])
    while queue:
        curr, depth = queue.popleft()
        if depth > max_depth or curr in downstream_visited:
            continue
        downstream_visited.add(curr)

        callees = graph.forward_graph.get(curr, set())
        for callee in callees:
            callee_file = graph.symbol_to_file.get(callee, "unknown")
            if callee_file != "unknown":
                impacted_files.add(callee_file)
            downstream_list.append({
                "symbol": callee,
                "file_path": callee_file,
                "depth": depth,
                "called_by": curr,
            })
            if depth < max_depth:
                queue.append((callee, depth + 1))

    total_impact = len(impacted_files)
    if total_impact >= 5:
        risk_level = "HIGH"
        risk_summary = f"High architectural impact: affects {total_impact} dependent files across {len(upstream_list)} caller nodes."
    elif total_impact >= 2:
        risk_level = "MEDIUM"
        risk_summary = f"Moderate blast radius: affects {total_impact} files across {len(upstream_list)} call sites."
    else:
        risk_level = "LOW"
        risk_summary = f"Localized blast radius: affects {total_impact} files with minimal cross-module propagation."

    return BlastRadiusReport(
        target_file=normalized_target,
        target_symbol=target_symbol,
        upstream_callers=upstream_list,
        downstream_callees=downstream_list,
        impacted_files=sorted(list(impacted_files)),
        risk_level=risk_level,
        risk_summary=risk_summary,
        depth_reached=max_depth,
    )


def generate_repomap(
    project_root: Path,
    max_tokens: int = 2048,
    top_n: int = 50,
) -> str:
    """Generates an indented, PageRank-centralized AST RepoMap fitting strictly within token budget."""
    graph = build_project_ast_graph(project_root)

    sorted_symbols = sorted(graph.symbols.values(), key=lambda s: s.pagerank, reverse=True)
    if not sorted_symbols:
        return "# UniGov AST RepoMap: No source symbols identified."

    files_to_symbols: Dict[str, List[SymbolTag]] = defaultdict(list)
    for sym in sorted_symbols[:top_n]:
        files_to_symbols[sym.file_path].append(sym)

    lines: List[str] = [
        "# ⬢ UniGov AST RepoMap (PageRank Centrality)",
        f"# Total Identified Symbols: {len(graph.symbols)} | Displaying Top {min(top_n, len(sorted_symbols))}",
        "",
    ]

    for file_path, syms in sorted(files_to_symbols.items()):
        file_pr = max(s.pagerank for s in syms)
        lines.append(f"📁 {file_path} (Max PR: {file_pr:.4f})")
        for s in syms:
            icon = "🔷" if s.kind == "class" else ("🔶" if s.kind == "interface" else "🔹")
            sig_snippet = s.signature if s.signature else s.name
            lines.append(f"  {icon} {sig_snippet} [L{s.line_no}] (PR: {s.pagerank:.4f})")
        lines.append("")

    full_map = "\n".join(lines)
    budget = calculate_token_budget(full_map, context_window=max_tokens)

    if budget["estimated_tokens"] > max_tokens:
        while len(lines) > 5 and estimate_token_count("\n".join(lines)) > max_tokens:
            lines.pop()
        lines.append(f"... [Truncated to stay within {max_tokens} token budget]")
        full_map = "\n".join(lines)

    return full_map
