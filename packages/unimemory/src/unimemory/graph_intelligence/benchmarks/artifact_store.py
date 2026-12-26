"""Atomic, digest-validated storage for immutable benchmark result artifacts."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from unimemory.graph_intelligence.benchmarks.contracts import (
    BENCHMARK_SCHEMA_VERSION,
    BenchmarkResultRecord,
    benchmark_digest,
)


_ARTIFACT_ID_PATTERN = re.compile(r"^[a-f0-9]{64}$")


class BenchmarkArtifactStore:
    """Store result artifacts separately from authoritative memory databases."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.root.is_dir():
            raise NotADirectoryError(self.root)

    def _path_for(self, artifact_id: str) -> Path:
        if not _ARTIFACT_ID_PATTERN.fullmatch(artifact_id):
            raise ValueError("artifact_id must be a 64-character lowercase SHA-256 digest")
        return self.root / f"{artifact_id}.json"

    @staticmethod
    def _canonical_json(value: Any) -> bytes:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        ).encode("utf-8")

    def publish(self, result: BenchmarkResultRecord) -> str:
        """Validate and atomically publish; identical content is idempotent."""
        validated = BenchmarkResultRecord.model_validate(result.model_dump(mode="python"))
        artifact_id = benchmark_digest(validated)
        destination = self._path_for(artifact_id)
        envelope = {
            "schema_version": BENCHMARK_SCHEMA_VERSION,
            "artifact_id": artifact_id,
            "result": validated.model_dump(mode="json"),
        }
        payload = self._canonical_json(envelope)

        if destination.is_symlink():
            raise PermissionError("refusing to overwrite a symlinked benchmark artifact")
        if destination.exists():
            existing = self.load(artifact_id)
            if existing == validated:
                return artifact_id
            raise RuntimeError("artifact digest collision or inconsistent existing artifact")

        fd, temp_name = tempfile.mkstemp(
            prefix=".benchmark-result-",
            suffix=".tmp",
            dir=self.root,
        )
        temp_path = Path(temp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, destination)
            dir_fd = os.open(self.root, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
        return artifact_id

    def load(self, artifact_id: str) -> BenchmarkResultRecord:
        """Load and verify both the envelope identity and result content digest."""
        path = self._path_for(artifact_id)
        if path.is_symlink():
            raise PermissionError("refusing to read a symlinked benchmark artifact")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or set(raw) != {"schema_version", "artifact_id", "result"}:
            raise ValueError("invalid benchmark artifact envelope")
        if raw["schema_version"] != BENCHMARK_SCHEMA_VERSION:
            raise ValueError("unsupported benchmark artifact schema version")
        if raw["artifact_id"] != artifact_id:
            raise ValueError("benchmark artifact ID does not match requested ID")
        result = BenchmarkResultRecord.model_validate(raw["result"])
        if benchmark_digest(result) != artifact_id:
            raise ValueError("benchmark artifact content digest mismatch")
        return result

    def list_artifact_ids(self) -> tuple[str, ...]:
        """List only well-formed artifact names; callers validate content with load()."""
        return tuple(
            sorted(
                path.stem
                for path in self.root.glob("*.json")
                if _ARTIFACT_ID_PATTERN.fullmatch(path.stem) and not path.is_symlink()
            )
        )

    def delete(self, artifact_id: str) -> bool:
        """Delete one digest-addressed artifact; never accepts arbitrary paths."""
        path = self._path_for(artifact_id)
        if path.is_symlink():
            raise PermissionError("refusing to delete a symlinked benchmark artifact")
        if not path.exists():
            return False
        path.unlink()
        dir_fd = os.open(self.root, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
        return True
