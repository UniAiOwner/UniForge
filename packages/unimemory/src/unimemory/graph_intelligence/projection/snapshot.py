"""Atomic persistence for disposable Uni-GIF graph snapshots.

This store is separate from authoritative UniMemory databases. It only writes
validated projection artifacts and never writes source facts.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from unimemory.graph_intelligence.contracts import GraphProjection, ProjectionScope


_SNAPSHOT_ID_RE = re.compile(r"^gif_[a-f0-9]{24}$")


class GraphSnapshotStore:
    """Publish, load and prune immutable projection artifacts atomically."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, snapshot_id: str) -> Path:
        if not _SNAPSHOT_ID_RE.fullmatch(snapshot_id):
            raise ValueError("invalid graph snapshot id")
        return self.root / f"{snapshot_id}.json"

    @staticmethod
    def _logical_signature(projection: GraphProjection) -> dict[str, Any]:
        manifest = projection.manifest
        return {
            "snapshot_id": manifest.snapshot_id,
            "schema_version": manifest.schema_version,
            "source_revision": manifest.source_revision,
            "scope": manifest.scope.model_dump(mode="json"),
            "temporal": manifest.temporal.model_dump(mode="json"),
            "node_count": manifest.node_count,
            "edge_count": manifest.edge_count,
            "content_digest": manifest.content_digest,
            "status": manifest.status.value,
            "warnings": list(manifest.warnings),
        }

    def publish(self, projection: GraphProjection) -> Path:
        """Atomically publish a validated snapshot; repeat publishes are idempotent."""
        target = self._path_for(projection.manifest.snapshot_id)
        if target.is_symlink():
            raise PermissionError("refusing to publish over a symlinked graph snapshot")
        if target.exists():
            existing = self.load(projection.manifest.snapshot_id)
            if self._logical_signature(existing) != self._logical_signature(projection):
                raise ValueError("snapshot id collision: existing artifact has different content")
            return target

        payload = json.dumps(
            projection.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{projection.manifest.snapshot_id}.",
                suffix=".tmp",
                dir=self.root,
                delete=False,
            ) as handle:
                temp_path = Path(handle.name)
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, target)
            try:
                directory_fd = os.open(self.root, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                # Atomic rename still holds on platforms without directory fsync.
                pass
            return target
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def load(self, snapshot_id: str) -> GraphProjection:
        path = self._path_for(snapshot_id)
        if path.is_symlink():
            raise PermissionError("refusing to read a symlinked graph snapshot")
        if not path.is_file():
            raise FileNotFoundError(f"graph snapshot not found: {snapshot_id}")
        return GraphProjection.model_validate_json(path.read_text(encoding="utf-8"))

    def list_snapshots(self, *, scope: ProjectionScope | None = None) -> list[GraphProjection]:
        projections = [
            self.load(path.stem)
            for path in sorted(self.root.glob("gif_*.json"), key=lambda item: item.name)
        ]
        if scope is not None:
            projections = [item for item in projections if item.manifest.scope == scope]
        return projections

    def delete(self, snapshot_id: str) -> bool:
        path = self._path_for(snapshot_id)
        if not path.exists():
            return False
        path.unlink()
        return True

    def prune(self, *, scope: ProjectionScope, keep_latest: int = 1) -> list[str]:
        """Delete older snapshots only inside the explicitly selected scope."""
        if keep_latest < 1:
            raise ValueError("keep_latest must be at least 1")
        items = self.list_snapshots(scope=scope)
        ordered = sorted(
            items,
            key=lambda item: (item.manifest.created_at, item.manifest.snapshot_id),
            reverse=True,
        )
        removed: list[str] = []
        for item in ordered[keep_latest:]:
            if self.delete(item.manifest.snapshot_id):
                removed.append(item.manifest.snapshot_id)
        return removed
