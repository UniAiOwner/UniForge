"""WS-06: Controlled Visual Baseline Manager (approval separated from capture)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict


class VisualBaselineManager:
    """Manages approved visual baselines; captures never auto-promote to baselines."""

    def __init__(self, baselines_dir: Path) -> None:
        self.root = Path(baselines_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, name: str) -> Path:
        if not name or "/" in name or "\\" in name or ".." in name:
            raise ValueError(f"Unsafe baseline name: '{name}'")
        candidate = (self.root / f"{name}.png").resolve()
        if not candidate.is_relative_to(self.root):
            raise PermissionError(f"Baseline path escapes root: '{name}'")
        if candidate.is_symlink():
            raise PermissionError(f"Baseline path must not be a symlink: '{name}'")
        return candidate

    def approve_baseline(
        self,
        name: str,
        screenshot_path: Path,
        *,
        approved_by: str,
        reason: str,
    ) -> Path:
        """Explicitly approve a captured PNG as an authoritative baseline."""
        if not approved_by.strip():
            raise ValueError("approved_by reviewer is required")
        src = Path(screenshot_path).resolve(strict=True)
        raw = src.read_bytes()
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Cannot approve non-PNG file as visual baseline")

        dest = self._safe_resolve(name)
        dest.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()[:16]
        meta_path = dest.with_suffix(".approved.json")
        meta: Dict[str, str] = {
            "baseline_name": name,
            "sha256": sha,
            "approved_by": approved_by,
            "reason": reason,
            "approved_at": datetime.now(timezone.utc).isoformat(),
        }
        meta_path.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return dest

    def get_approved_baseline(self, name: str) -> Path | None:
        """Return baseline PNG path ONLY if both image and `.approved.json` exist and match SHA-256."""
        dest = self._safe_resolve(name)
        meta_path = dest.with_suffix(".approved.json")
        if not dest.is_file() or not meta_path.is_file():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            actual_sha = hashlib.sha256(dest.read_bytes()).hexdigest()[:16]
            if meta.get("sha256") != actual_sha:
                return None
        except (OSError, json.JSONDecodeError):
            return None
        return dest
