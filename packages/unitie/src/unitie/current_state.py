"""Cross-domain Current-State Projector & Drift Detector (`UF-TIE-03`)."""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
from typing import Dict, List, Optional

from unitie.contracts import ArtifactKind, ArtifactRef, CurrentSystemModel, EvidenceRef
from unitie.ledger import TemporalEvidenceLedger, _artifact_id

_IGNORED_PARTS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", "node_modules"}
_PATH_REF_RE = re.compile(r"`([A-Za-z0-9_./\-]+\.(?:py|kt|kts|ts|tsx|md|json|toml|yaml|yml|sql))`")


def _classify_kind(rel_path: str) -> ArtifactKind:
    lower = rel_path.lower()
    if "test_" in lower or "/tests/" in lower or lower.startswith("tests/"):
        return "test"
    if lower.endswith((".md", ".rst")):
        return "doc"
    if "token" in lower or "theme" in lower:
        return "ui_token"
    if "screen" in lower or "ui_designer" in lower:
        return "ui_screen"
    if lower.endswith(".sql") or "schema" in lower or "migration" in lower:
        return "schema"
    if "api" in lower or "route" in lower:
        return "api"
    if lower.endswith((".py", ".kt", ".kts", ".ts", ".tsx")):
        return "module"
    return "infra"


def _python_symbol_signature(raw_text: str) -> Optional[str]:
    try:
        tree = ast.parse(raw_text)
    except SyntaxError:
        return None
    symbols = [
        node.name
        for node in tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    if not symbols:
        return None
    return hashlib.sha256(",".join(sorted(symbols)).encode("utf-8")).hexdigest()[:16]


def build_current_system_model(
    repo_path: Path | str,
    *,
    project_scope: str,
    ledger: Optional[TemporalEvidenceLedger] = None,
    max_files: int = 2000,
) -> CurrentSystemModel:
    """Inspect current workspace artifacts, domain coverage, and documented-vs-actual drift."""
    root = Path(repo_path).resolve()
    now = datetime.now(timezone.utc)
    artifacts: List[ArtifactRef] = []
    doc_refs: Dict[str, List[str]] = {}
    kind_counts: Dict[str, int] = {}

    for path in sorted(root.rglob("*")):
        if len(artifacts) >= max_files:
            break
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if any(part in _IGNORED_PARTS or part.endswith(".egg-info") for part in path.parts):
            continue
        if path.suffix.lower() not in {".py", ".kt", ".kts", ".ts", ".tsx", ".md", ".json", ".toml", ".yaml", ".yml", ".sql"}:
            continue

        raw_bytes = path.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        kind = _classify_kind(rel)
        kind_counts[kind] = kind_counts.get(kind, 0) + 1

        sym_sig: Optional[str] = None
        if path.suffix == ".py":
            sym_sig = _python_symbol_signature(raw_bytes.decode("utf-8", errors="ignore"))
        elif kind == "doc":
            text = raw_bytes.decode("utf-8", errors="ignore")
            refs = [m for m in _PATH_REF_RE.findall(text) if "/" in m]
            if refs:
                doc_refs[rel] = refs

        artifacts.append(
            ArtifactRef(
                artifact_id=_artifact_id(project_scope, rel),
                artifact_kind=kind,
                project_scope=project_scope,
                path=rel,
                symbol_signature=sym_sig,
                sha256=sha256,
            )
        )

    existing_paths = {a.path for a in artifacts}
    drift_findings: List[str] = []
    for doc_path, refs in sorted(doc_refs.items()):
        for ref in refs:
            if ref not in existing_paths and not (root / ref).exists():
                drift_findings.append(f"DOC_PATH_MISSING: {doc_path} references missing `{ref}`")

    total = max(len(artifacts), 1)
    domain_coverage = {
        "code": round((kind_counts.get("module", 0) + kind_counts.get("code", 0)) / total, 4),
        "test": round(kind_counts.get("test", 0) / total, 4),
        "doc": round(kind_counts.get("doc", 0) / total, 4),
        "ui": round((kind_counts.get("ui_token", 0) + kind_counts.get("ui_screen", 0)) / total, 4),
        "schema_api": round((kind_counts.get("schema", 0) + kind_counts.get("api", 0)) / total, 4),
    }

    ev_id = f"curr:{project_scope}:{int(now.timestamp())}"
    if ledger is not None:
        digest = hashlib.sha256("\n".join(a.sha256 for a in artifacts).encode("utf-8")).hexdigest()
        ledger.record_evidence(
            EvidenceRef(
                evidence_id=ev_id,
                source_kind="workspace_scan",
                source_uri=str(root),
                sha256=digest,
                authority="workspace",
                event_time=now,
                observed_at=now,
                project_scope=project_scope,
            )
        )

    return CurrentSystemModel(
        model_id=f"csm-{project_scope}-{int(now.timestamp())}",
        project_scope=project_scope,
        observed_at=now,
        domain_coverage=domain_coverage,
        drift_findings=drift_findings,
        artifacts=artifacts,
        evidence_ids=[ev_id],
    )
