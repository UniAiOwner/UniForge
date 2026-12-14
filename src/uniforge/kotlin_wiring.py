"""Kotlin Vertical Wiring Graph Extractor for UniForge.

Maps Android/Kotlin applications across 4 architectural layers:
  Screen (@Composable) -> ViewModel -> Repository -> Room DAO/Entity -> Firestore Collection

Writes `.unigov/wiring_graph.json` so any engineer or agent can trace
feature wiring in milliseconds without blind grep loops.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_SKIP_DIRS = {".git", "build", ".gradle", "node_modules", ".unigov", "__pycache__", ".venv", "dist"}
_SCREEN_RE = re.compile(r"@Composable\s+(?:public\s+|internal\s+)?fun\s+([A-Za-z0-9_]*Screen[A-Za-z0-9_]*)")
_VIEWMODEL_RE = re.compile(r"\bclass\s+([A-Za-z0-9_]+ViewModel)\b")
_DAO_RE = re.compile(r"@Dao\b[\s\S]{0,120}?\binterface\s+([A-Za-z0-9_]+Dao)\b")
_ENTITY_RE = re.compile(r"@Entity\s*\(([^)]*)\)[\s\S]{0,120}?\b(?:data\s+)?class\s+([A-Za-z0-9_]+)\b")
_TABLE_NAME_RE = re.compile(r'tableName\s*=\s*"([A-Za-z0-9_]+)"')
_REPO_CLASS_RE = re.compile(r"\b(?:class|object)\s+([A-Za-z0-9_]+(?:Repository|Engine|Manager|Pusher))\b")
_COLLECTION_RE = re.compile(r'\.collection\s*\(\s*"([A-Za-z0-9_\-]+)"\s*\)')


def _iter_kotlin_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*.kt"):
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        norm = str(path).replace("\\", "/").lower()
        if "/test/" in norm or "/androidtest/" in norm:
            continue
        files.append(path)
    return sorted(files)


def _find_refs(text: str, candidates: set[str]) -> list[str]:
    if not candidates:
        return []
    return sorted(name for name in candidates if re.search(rf"\b{re.escape(name)}\b", text))


def build_kotlin_wiring_graph(repo_root: Path, write_output: bool = True) -> dict[str, Any]:
    """Extract Screen -> ViewModel -> Repository -> DAO -> Entity -> Firestore wiring."""
    abs_root = repo_root.resolve()
    kt_files = _iter_kotlin_files(abs_root)

    file_texts: dict[str, str] = {}
    screens: dict[str, str] = {}
    viewmodels: dict[str, str] = {}
    repos: dict[str, str] = {}
    daos: dict[str, str] = {}
    entities: dict[str, dict[str, str]] = {}

    for path in kt_files:
        rel = str(path.relative_to(abs_root)).replace("\\", "/")
        text = path.read_text(encoding="utf-8", errors="ignore")
        file_texts[rel] = text

        for m in _SCREEN_RE.finditer(text):
            screens.setdefault(m.group(1), rel)
        for m in _VIEWMODEL_RE.finditer(text):
            viewmodels.setdefault(m.group(1), rel)
        for m in _REPO_CLASS_RE.finditer(text):
            repos.setdefault(m.group(1), rel)
        for m in _DAO_RE.finditer(text):
            daos.setdefault(m.group(1), rel)
        for m in _ENTITY_RE.finditer(text):
            tbl_match = _TABLE_NAME_RE.search(m.group(1))
            entities[m.group(2)] = {
                "file": rel,
                "table_name": tbl_match.group(1) if tbl_match else m.group(2),
            }

    vm_names = set(viewmodels.keys())
    repo_names = set(repos.keys())
    dao_names = set(daos.keys())
    entity_names = set(entities.keys())

    edges: list[dict[str, Any]] = []
    for name, rel in sorted(screens.items()):
        txt = file_texts[rel]
        edges.append({
            "layer": "SCREEN",
            "name": name,
            "file": rel,
            "uses_viewmodels": _find_refs(txt, vm_names),
        })

    for name, rel in sorted(viewmodels.items()):
        txt = file_texts[rel]
        edges.append({
            "layer": "VIEWMODEL",
            "name": name,
            "file": rel,
            "uses_repositories": [r for r in _find_refs(txt, repo_names) if r != name],
            "uses_daos": _find_refs(txt, dao_names),
        })

    for name, rel in sorted(repos.items()):
        txt = file_texts[rel]
        cols = sorted(set(_COLLECTION_RE.findall(txt)))
        edges.append({
            "layer": "REPOSITORY",
            "name": name,
            "file": rel,
            "uses_daos": _find_refs(txt, dao_names),
            "firestore_collections": cols,
        })

    for name, rel in sorted(daos.items()):
        txt = file_texts[rel]
        edges.append({
            "layer": "DAO",
            "name": name,
            "file": rel,
            "uses_entities": _find_refs(txt, entity_names),
        })

    graph = {
        "generated_at": datetime.now(UTC).isoformat(),
        "repo_root": str(abs_root),
        "counts": {
            "kotlin_files": len(kt_files),
            "screens": len(screens),
            "viewmodels": len(viewmodels),
            "repositories": len(repos),
            "daos": len(daos),
            "entities": len(entities),
        },
        "entities": entities,
        "wiring": edges,
    }

    if write_output:
        gov_dir = abs_root / ".unigov"
        gov_dir.mkdir(parents=True, exist_ok=True)
        out_path = gov_dir / "wiring_graph.json"
        out_path.write_text(json.dumps(graph, indent=2), encoding="utf-8")
        graph["output_path"] = str(out_path)

    return graph
