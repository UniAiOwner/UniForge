"""UniForge Repo Anatomy & Planning RAG Ingestion Engine.

Dissects any external Git repository URL or local repository path file-by-file,
writes a complete Markdown + JSON anatomy artifact into the active project's
PLANNING/REPO_ANATOMY/ directory, and incrementally syncs it into UniMemory RAG.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_CLONE_BASE = Path(
    os.environ.get(
        "UNIFORGE_CLONE_BASE",
        str(Path(__file__).resolve().parents[3] / "Imp GitHub Projects for Future"),
    )
)
INERT_GIT_FLAGS = ("-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgSign=false")
SKIP_DIRS = frozenset({".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build", ".gradle", ".idea", "target"})
TEXT_EXTS = frozenset({".py", ".md", ".kt", ".java", ".ts", ".tsx", ".js", ".rs", ".toml", ".json", ".yaml", ".yml", ".sh", ".sql"})
MAX_FILE_BYTES = 1_000_000


def _derive_repo_name(repo_source: str) -> str:
    cleaned = repo_source.rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    name = cleaned.split("/")[-1].split(":")[-1]
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    if not safe:
        raise ValueError(f"Cannot derive repository name from '{repo_source}'.")
    return safe


def resolve_or_clone_repo(repo_source: str, clone_base_dir: Optional[Path] = None) -> Path:
    """Resolve a local repository path or shallow-clone/pull a remote Git URL."""
    candidate = Path(repo_source).expanduser()
    if candidate.exists():
        if not candidate.is_dir():
            raise ValueError(f"Repository path is not a directory: {candidate}")
        return candidate.resolve()

    if not re.match(r"^(https?://|ssh://|git@|file://)", repo_source):
        raise ValueError(f"Repository path does not exist and is not a valid Git URL: {repo_source}")

    base = (clone_base_dir or DEFAULT_CLONE_BASE).expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    repo_name = _derive_repo_name(repo_source)
    target_dir = base / repo_name

    if target_dir.exists() and (target_dir / ".git").exists():
        proc = subprocess.run(
            ["git", *INERT_GIT_FLAGS, "-C", str(target_dir), "pull", "--ff-only"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            # Keep existing local clone if offline or non-ff, but surface cleanly
            pass
        return target_dir.resolve()

    if target_dir.exists():
        return target_dir.resolve()

    proc = subprocess.run(
        ["git", *INERT_GIT_FLAGS, "clone", "--depth", "1", repo_source, str(target_dir)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to clone '{repo_source}': {proc.stderr.strip() or proc.stdout.strip()}")
    return target_dir.resolve()


def _extract_python_anatomy(text: str) -> Dict[str, Any]:
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return {"parse_error": f"SyntaxError line {exc.lineno}: {exc.msg}", "classes": [], "functions": [], "imports": []}

    doc = (ast.get_docstring(tree) or "").splitlines()[0].strip() if ast.get_docstring(tree) else ""
    classes: List[Dict[str, Any]] = []
    functions: List[str] = []
    imports: List[str] = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes.append({"name": node.name, "methods": methods})
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
        elif isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)

    return {"summary": doc, "classes": classes, "functions": functions, "imports": sorted(set(imports))}


def _extract_markdown_anatomy(text: str) -> Dict[str, Any]:
    headings = [m.group(0).strip() for m in re.finditer(r"^#{1,3}\s+.+$", text, flags=re.M)]
    first_line = next((ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")), "")
    return {"summary": first_line[:200], "headings": headings[:25]}


def _extract_code_regex_anatomy(text: str) -> Dict[str, Any]:
    symbols = re.findall(
        r"^\s*(?:export\s+)?(?:public\s+|private\s+|internal\s+)?(?:class|interface|object|struct|enum|fun|function|def|fn)\s+([A-Za-z0-9_]+)",
        text,
        flags=re.M,
    )
    return {"symbols": symbols[:40]}


def dissect_file_anatomy(file_path: Path, repo_root: Path) -> Dict[str, Any]:
    """Extract deterministic structural anatomy for a single repository file."""
    rel = str(file_path.relative_to(repo_root))
    raw_bytes = file_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    text = raw_bytes.decode("utf-8", errors="replace")
    lines = len(text.splitlines())
    ext = file_path.suffix.lower()

    details: Dict[str, Any] = {}
    if ext == ".py":
        details = _extract_python_anatomy(text)
    elif ext == ".md":
        details = _extract_markdown_anatomy(text)
    elif ext in {".kt", ".java", ".ts", ".tsx", ".js", ".rs"}:
        details = _extract_code_regex_anatomy(text)
    elif ext == ".json":
        try:
            loaded = json.loads(text)
            if isinstance(loaded, dict):
                details = {"top_keys": list(loaded.keys())[:25]}
        except ValueError:
            details = {"parse_error": "Invalid JSON"}

    return {
        "path": rel,
        "ext": ext or "(none)",
        "lines": lines,
        "bytes": len(raw_bytes),
        "sha256": sha256,
        **details,
    }


def dissect_repository(repo_root: Path) -> Dict[str, Any]:
    """Walk every non-ignored text file in repo_root and build a full anatomy manifest."""
    repo_root = Path(repo_root).resolve()
    files_data: List[Dict[str, Any]] = []
    ext_counts: Dict[str, int] = {}

    for path in sorted(repo_root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.relative_to(repo_root).parts):
            continue
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_EXTS and path.name not in {"Makefile", "Dockerfile"}:
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            continue
        info = dissect_file_anatomy(path, repo_root)
        files_data.append(info)
        ext_counts[info["ext"]] = ext_counts.get(info["ext"], 0) + 1

    return {
        "repo_name": repo_root.name,
        "repo_root": str(repo_root),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "total_files": len(files_data),
        "total_lines": sum(f["lines"] for f in files_data),
        "extensions": ext_counts,
        "files": files_data,
    }


def render_anatomy_markdown(manifest: Dict[str, Any]) -> str:
    """Render a complete, human- and RAG-readable Markdown anatomy document."""
    lines = [
        f"# Repository Complete Anatomy: `{manifest['repo_name']}`",
        "",
        f"- **Source Root:** `{manifest['repo_root']}`",
        f"- **Analyzed At:** `{manifest['analyzed_at']}`",
        f"- **Total Files Dissected:** `{manifest['total_files']}`",
        f"- **Total Lines:** `{manifest['total_lines']}`",
        "",
        "## File-by-File Inventory",
        "",
        "| Path | Type | Lines | Key Symbols / Headings / Summary |",
        "| :--- | :--- | ---: | :--- |",
    ]
    for f in manifest["files"]:
        parts: List[str] = []
        if f.get("summary"):
            parts.append(f["summary"].replace("|", "/").replace("\n", " ")[:100])
        if f.get("classes"):
            cls_str = ", ".join(f"{c['name']}({len(c['methods'])})" for c in f["classes"][:6])
            parts.append(f"classes: {cls_str}")
        if f.get("functions"):
            parts.append("funcs: " + ", ".join(f["functions"][:8]))
        if f.get("symbols"):
            parts.append("symbols: " + ", ".join(f["symbols"][:8]))
        if f.get("headings"):
            parts.append("headings: " + ", ".join(h.lstrip("# ") for h in f["headings"][:5]))
        if f.get("top_keys"):
            parts.append("keys: " + ", ".join(str(k) for k in f["top_keys"][:8]))
        summary_col = "; ".join(parts).replace("|", "/") or "—"
        lines.append(f"| `{f['path']}` | `{f['ext']}` | {f['lines']} | {summary_col} |")

    return "\n".join(lines) + "\n"


def ingest_repo_anatomy(
    repo_source: str,
    project_root: Path,
    *,
    clone_base_dir: Optional[Path] = None,
    sync_rag: bool = True,
    memory_engine: Any = None,
) -> Dict[str, Any]:
    """Resolve/clone repo, dissect every file, write PLANNING/REPO_ANATOMY artifacts, and sync Planning RAG."""
    proj = Path(project_root).resolve()
    repo_root = resolve_or_clone_repo(repo_source, clone_base_dir=clone_base_dir)
    manifest = dissect_repository(repo_root)

    anatomy_dir = proj / "PLANNING" / "REPO_ANATOMY"
    anatomy_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9_-]", "_", manifest["repo_name"]).upper()
    md_path = anatomy_dir / f"{slug}_COMPLETE_ANATOMY.md"
    json_path = anatomy_dir / f"{slug}_ANATOMY.json"

    md_path.write_text(render_anatomy_markdown(manifest), encoding="utf-8")
    json_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    rag_sync: Optional[Dict[str, Any]] = None
    owned_memory_engine = False
    if sync_rag:
        if memory_engine is None:
            from uniforge.memory_routing import open_project_memory_engine

            memory_engine = open_project_memory_engine(proj, register_if_missing=True)
            owned_memory_engine = True
        else:
            bound_scope = getattr(getattr(memory_engine, "semantic", None), "project_scope", None)
            bound_path = getattr(
                getattr(memory_engine, "project_intelligence", None),
                "expected_database_path",
                None,
            )
            if bound_scope != proj.name or bound_path is None:
                raise PermissionError(
                    "Repository anatomy sync requires a project-registry-bound UniMemory engine"
                )
        try:
            rag_sync = memory_engine.sync_project_knowledge(
                project_path=proj,
                project_scope=proj.name,
            )
        finally:
            if owned_memory_engine:
                memory_engine.close()

    return {
        "success": True,
        "repo_name": manifest["repo_name"],
        "repo_root": str(repo_root),
        "total_files": manifest["total_files"],
        "total_lines": manifest["total_lines"],
        "markdown_path": str(md_path),
        "json_path": str(json_path),
        "rag_sync": rag_sync,
    }
