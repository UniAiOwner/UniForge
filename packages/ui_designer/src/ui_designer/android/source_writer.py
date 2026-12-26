"""WS-12 & WS-20: Safe, Atomic, Manifest-Checked Output Writer."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Dict, List

from ui_designer.android.ir import GeneratedSourceArtifact


class SafeSourceWriter:
    """Writes generated artifacts safely within output_root with ownership checks."""

    MANIFEST_REL = "generated/compiler_manifest.json"

    def write_artifacts(
        self,
        output_root: Path,
        artifacts: List[GeneratedSourceArtifact],
        *,
        compilation_id: str,
        input_hash: str,
        force: bool = False,
    ) -> List[str]:
        """Atomically write artifacts into `output_root`, rejecting escapes or unmanaged overwrites."""
        root = Path(output_root).resolve()
        root.mkdir(parents=True, exist_ok=True)

        manifest_path = (root / self.MANIFEST_REL).resolve()
        managed_files: set[str] = set()
        if manifest_path.is_file():
            try:
                old = json.loads(manifest_path.read_text(encoding="utf-8"))
                managed_files = set(old.get("files", {}).keys())
            except (OSError, json.JSONDecodeError) as exc:
                if not force:
                    raise ValueError(f"Existing compiler manifest is unreadable: {exc}") from exc

        resolved_targets: List[tuple[Path, GeneratedSourceArtifact]] = []
        seen_rel: set[str] = set()
        for art in artifacts:
            rel = art.rel_path.replace("\\", "/").lstrip("/")
            if not rel or ".." in Path(rel).parts:
                raise ValueError(f"Unsafe artifact relative path: '{art.rel_path}'")
            if rel in seen_rel:
                raise ValueError(f"Duplicate artifact path generated: '{rel}'")
            seen_rel.add(rel)

            dest = (root / rel).resolve()
            if not dest.is_relative_to(root):
                raise PermissionError(f"Output path escapes root: '{rel}'")
            if dest.exists() and dest.is_symlink():
                raise PermissionError(f"Refusing to overwrite symlink target: '{rel}'")
            if dest.exists() and rel not in managed_files and not force:
                raise FileExistsError(
                    f"Refusing to overwrite unmanaged existing file '{rel}' without force=True"
                )
            resolved_targets.append((dest, art))

        written: List[str] = []
        for dest, art in resolved_targets:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=str(dest.parent), delete=False
            ) as tmp:
                tmp.write(art.content)
                tmp_path = Path(tmp.name)
            tmp_path.replace(dest)
            written.append(art.rel_path)

        manifest_payload: Dict[str, object] = {
            "compilation_id": compilation_id,
            "input_hash": input_hash,
            "files": {art.rel_path: art.sha256 for art in sorted(artifacts, key=lambda a: a.rel_path)},
        }
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        written.append(self.MANIFEST_REL)
        return sorted(written)
