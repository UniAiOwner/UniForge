"""Stdlib-only Python-scope CycloneDX 1.5 JSON SBOM emitter for UniVerify."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re
import tomllib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from univerify.sbom_models import SbomComponent, SbomReport


def _norm_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower().strip()


def _parse_uv_lock_hashes(lock_path: Path) -> Dict[str, str]:
    """Extract package -> sha256 from uv.lock when present."""
    if not lock_path.is_file():
        return {}
    try:
        data = tomllib.loads(lock_path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    hashes: Dict[str, str] = {}
    for pkg in data.get("package", []):
        name = _norm_pkg(str(pkg.get("name", "")))
        sdist = pkg.get("sdist") or {}
        h = sdist.get("hash") or ""
        if not h:
            wheels = pkg.get("wheels") or []
            if wheels and isinstance(wheels, list):
                h = str(wheels[0].get("hash") or "")
        if name and h.startswith("sha256:"):
            hashes[name] = h.split(":", 1)[1]
    return hashes


def generate_cyclonedx_sbom(project_root: Path) -> SbomReport:
    """Emit a deterministic stdlib-only CycloneDX 1.5 JSON SBOM for Python dependencies."""
    root = Path(project_root).resolve()
    pyproject = root / "pyproject.toml"
    project_name = root.name
    declared: List[str] = []

    if pyproject.is_file():
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8", errors="replace"))
            proj = data.get("project", {})
            project_name = str(proj.get("name") or project_name)
            for dep in proj.get("dependencies", []):
                dep_name = re.split(r"[><=!~;\[\s]", str(dep), maxsplit=1)[0].strip()
                if dep_name:
                    declared.append(dep_name)
        except (OSError, tomllib.TOMLDecodeError):
            pass

    lock_hashes = _parse_uv_lock_hashes(root / "uv.lock")
    installed: Dict[str, str] = {}
    for dist in importlib.metadata.distributions():
        name = dist.metadata.get("Name") or ""
        if name:
            installed[_norm_pkg(name)] = str(dist.version)

    target_names = sorted({_norm_pkg(n) for n in declared} or set(installed.keys()))
    components: List[SbomComponent] = []
    for pkg in target_names:
        ver = installed.get(pkg, "0.0.0-uninstalled")
        sha = lock_hashes.get(pkg)
        purl = f"pkg:pypi/{pkg}@{ver}"
        components.append(
            SbomComponent(
                name=pkg,
                version=ver,
                purl=purl,
                scope="required",
                sha256=sha,
            )
        )

    ts = datetime.now(timezone.utc).isoformat()
    serial = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f'cyclonedx:{project_name}:{len(components)}')}"
    cdx_components = []
    for comp in components:
        entry = {
            "type": "library",
            "name": comp.name,
            "version": comp.version,
            "purl": comp.purl,
            "scope": comp.scope,
        }
        if comp.sha256:
            entry["hashes"] = [{"alg": "SHA-256", "content": comp.sha256}]
        cdx_components.append(entry)

    raw_doc = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": serial,
        "version": 1,
        "metadata": {
            "timestamp": ts,
            "component": {"type": "application", "name": project_name},
        },
        "components": cdx_components,
    }
    doc_sha = hashlib.sha256(
        json.dumps(raw_doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return SbomReport(
        serial_number=serial,
        timestamp=ts,
        project_name=project_name,
        components=components,
        document_sha256=doc_sha,
        raw_document=raw_doc,
    )


__all__ = ["generate_cyclonedx_sbom"]
