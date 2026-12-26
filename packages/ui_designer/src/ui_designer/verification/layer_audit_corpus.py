"""Source corpus discovery and finding helpers for 14-layer static audit."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import List, Optional, Tuple

from ui_designer.core.models import (
    AuditSeverity,
    EvidenceType,
    LayerDefinition,
    LayerFinding,
    LayerId,
    LayerStatus,
    SourceDiscoveryStats,
)

_IGNORED_DIRS = {
    ".git",
    ".gradle",
    "build",
    ".idea",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
}
_SUPPORTED_EXTENSIONS = {".kt", ".xml", ".json", ".yaml", ".yml"}
_DEFAULT_MAX_FILE_BYTES = 1_048_576  # 1 MiB safety limit
_ROUTE_DEF_RE = re.compile(r'composable\s*\(\s*["\']([^"\']+)["\']\s*\)')


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def _make_static_finding(
    *,
    rule_id: str,
    check_id: str,
    layer_id: LayerDefinition | LayerId | str,
    status: LayerStatus,
    file_path: str,
    line: Optional[int],
    severity: AuditSeverity,
    evidence: str,
    evidence_type: EvidenceType,
    confidence: float,
    source_hash: Optional[str],
    remediation: str,
    limitations: Optional[List[str]] = None,
) -> LayerFinding:
    lid = layer_id.layer_id if isinstance(layer_id, LayerDefinition) else LayerId(layer_id)
    loc = f"{file_path}:{line or 0}:{rule_id}"
    return LayerFinding(
        finding_id=f"{rule_id}:{abs(hash(loc)) % 100000:05d}",
        rule_id=rule_id,
        check_id=check_id,
        layer_id=lid,
        status=status,
        static_status=status,
        runtime_status=LayerStatus.UNVERIFIED,
        tool="ui_designer.layer_audit",
        file_path=file_path,
        line=line,
        severity=severity,
        evidence=evidence,
        evidence_type=evidence_type,
        confidence=confidence,
        source_hash=source_hash,
        remediation=remediation,
        limitations=limitations or [],
    )


class _SourceCorpus:
    """Safely discovered, deterministically sorted repository source files."""

    def __init__(self, root: Path, max_file_bytes: int) -> None:
        self.root = root
        self.max_file_bytes = max_file_bytes
        self.kt_files: List[Tuple[str, str, str]] = []
        self.xml_files: List[Tuple[str, str, str]] = []
        self.token_files: List[Tuple[str, str, str]] = []
        self.other_supported: List[Tuple[str, str, str]] = []
        self.stats = self._scan()

    def _scan(self) -> SourceDiscoveryStats:
        discovered = 0
        excluded = 0
        supported_paths: List[str] = []
        unsupported_paths: List[str] = []
        unreadable_paths: List[str] = []
        tree_hasher = hashlib.sha256()

        all_paths = sorted(self.root.rglob("*"), key=lambda p: p.as_posix())
        for candidate in all_paths:
            if any(part in _IGNORED_DIRS for part in candidate.parts):
                excluded += 1
                continue
            if candidate.is_symlink():
                try:
                    resolved = candidate.resolve(strict=True)
                    if not resolved.is_relative_to(self.root):
                        excluded += 1
                        continue
                except OSError:
                    excluded += 1
                    continue
            if not candidate.is_file():
                continue

            discovered += 1
            rel = candidate.relative_to(self.root).as_posix()
            suffix = candidate.suffix.lower()
            if suffix not in _SUPPORTED_EXTENSIONS:
                unsupported_paths.append(rel)
                continue

            try:
                size = candidate.stat().st_size
                if size > self.max_file_bytes:
                    unreadable_paths.append(f"{rel} (exceeds {self.max_file_bytes} bytes)")
                    continue
                raw_bytes = candidate.read_bytes()
                text = raw_bytes.decode("utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                unreadable_paths.append(f"{rel} ({exc.__class__.__name__})")
                continue

            file_hash = _sha256_bytes(raw_bytes)
            tree_hasher.update(f"{rel}:{file_hash}\n".encode("utf-8"))
            supported_paths.append(rel)

            if suffix == ".kt":
                self.kt_files.append((rel, text, file_hash))
            elif suffix == ".xml":
                self.xml_files.append((rel, text, file_hash))
            elif suffix == ".json" and "token" in candidate.name.lower():
                self.token_files.append((rel, text, file_hash))
            else:
                self.other_supported.append((rel, text, file_hash))

        return SourceDiscoveryStats(
            discovered_files=discovered,
            supported_files=supported_paths,
            excluded_files=excluded,
            unsupported_files=unsupported_paths,
            unreadable_files=unreadable_paths,
            source_tree_hash=tree_hasher.hexdigest()[:16],
        )


def _aggregate_static_status(findings: List[LayerFinding], default_when_empty: LayerStatus) -> LayerStatus:
    if not findings:
        return default_when_empty
    statuses = {f.static_status for f in findings}
    if LayerStatus.FAIL in statuses:
        return LayerStatus.FAIL
    if LayerStatus.UNVERIFIED in statuses:
        return LayerStatus.UNVERIFIED
    if LayerStatus.WARN in statuses:
        return LayerStatus.WARN
    return LayerStatus.PASS


__all__ = [
    "_DEFAULT_MAX_FILE_BYTES",
    "_IGNORED_DIRS",
    "_ROUTE_DEF_RE",
    "_SUPPORTED_EXTENSIONS",
    "_SourceCorpus",
    "_aggregate_static_status",
    "_make_static_finding",
    "_sha256_bytes",
]
