"""
Immutable Artifact Identity (`UVM-R4`).
"""

from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional
from pydantic import BaseModel, Field

from univerify.evidence.canonicalization import canonical_sha256

_IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


class ArtifactIdentity(BaseModel, frozen=True):
    artifact_id: str
    artifact_sha256: str
    repository: str = "UniAiOwner/UniForge-2.0"
    branch: str = "unknown"
    commit_sha: str = "unknown"
    relative_path: str = ""
    file_inventory: Dict[str, str] = Field(default_factory=dict)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def compute_artifact_identity_from_code(
    code_text: str,
    *,
    filename: str = "code.py",
    repository: str = "UniAiOwner/UniForge-2.0",
    branch: str = "unknown",
    commit_sha: str = "unknown",
) -> ArtifactIdentity:
    digest = hashlib.sha256(code_text.encode("utf-8")).hexdigest()
    return ArtifactIdentity(
        artifact_id=f"art-{digest[:16]}",
        artifact_sha256=digest,
        repository=repository,
        branch=branch,
        commit_sha=commit_sha,
        relative_path=filename,
        file_inventory={filename: digest},
    )


def compute_artifact_identity_from_dir(
    root_dir: Path,
    *,
    repository: str = "UniAiOwner/UniForge-2.0",
    branch: str = "unknown",
    commit_sha: str = "unknown",
) -> ArtifactIdentity:
    root = root_dir.resolve()
    inventory: Dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in _IGNORED_DIRS and not (Path(dirpath) / d).is_symlink())
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            if fpath.is_symlink():
                resolved = fpath.resolve(strict=True)
                if root not in resolved.parents and resolved != root:
                    raise ValueError(f"SYMLINK_ESCAPE: {fpath} escapes {root}")
                continue
            if fpath.is_file():
                rel = fpath.relative_to(root).as_posix()
                inventory[rel] = hashlib.sha256(fpath.read_bytes()).hexdigest()

    sorted_inv = dict(sorted(inventory.items()))
    dir_digest = canonical_sha256(sorted_inv)
    return ArtifactIdentity(
        artifact_id=f"art-{dir_digest[:16]}",
        artifact_sha256=dir_digest,
        repository=repository,
        branch=branch,
        commit_sha=commit_sha,
        relative_path=".",
        file_inventory=sorted_inv,
    )
