"""P12.3: Autonomous Application Generation & Idempotent Manifest Engine."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import List

from ui_designer.android.compiler import AndroidComposeCompiler
from ui_designer.autonomous.models import (
    GeneratedArtifact,
    GeneratedSourceManifest,
    GenerationRequest,
)
from ui_designer.core.designer import UniUiDesigner

_MANIFEST_FILENAME = ".uniforge_generated_manifest.json"
logger = logging.getLogger(__name__)


class AutonomousGenerationEngine:
    """Generates multi-screen Android apps in isolated workspaces with idempotency."""

    def generate(self, request: GenerationRequest) -> GeneratedSourceManifest:
        ws = Path(request.workspace_dir).resolve()
        ws.mkdir(parents=True, exist_ok=True)
        manifest_path = ws / _MANIFEST_FILENAME

        # Idempotency check: reuse existing generated artifacts if inputs & version match
        if manifest_path.is_file() and not request.dry_run:
            try:
                existing = GeneratedSourceManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
                if (
                    existing.input_checksum == request.input_checksum
                    and existing.generator_version == request.generator_version
                    and all((ws / art.relative_path).is_file() for art in existing.artifacts)
                ):
                    return existing.model_copy(update={"reused_without_rewrite": True})
            except (OSError, ValueError) as exc:
                logger.debug("Ignoring stale or invalid generation manifest %s: %s", manifest_path, exc)

        # Track pre-existing user-owned files so we never silently delete them
        prior_generated: set[str] = set()
        if manifest_path.is_file():
            try:
                old = GeneratedSourceManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
                prior_generated = {a.relative_path for a in old.artifacts}
            except (OSError, ValueError):
                prior_generated = set()

        user_files: List[str] = []
        for p in ws.rglob("*"):
            if p.is_file() and p.name != _MANIFEST_FILENAME:
                rel = str(p.relative_to(ws))
                if rel not in prior_generated:
                    user_files.append(rel)

        designer = UniUiDesigner()
        ctx = designer.build_product_context(request.contract.app_name)
        ds = designer.generate_design_system(ctx, style_contract=request.style_contract)

        if not request.dry_run:
            AndroidComposeCompiler().compile_application(
                request.contract,
                ds,
                output_dir=ws,
            )

        artifacts: List[GeneratedArtifact] = []
        for p in sorted(ws.rglob("*")):
            if p.is_file() and p.name != _MANIFEST_FILENAME:
                rel = str(p.relative_to(ws))
                if rel in user_files:
                    continue
                raw = p.read_bytes()
                artifacts.append(
                    GeneratedArtifact(
                        relative_path=rel,
                        sha256=hashlib.sha256(raw).hexdigest(),
                        byte_size=len(raw),
                        owner="generated",
                    )
                )

        manifest = GeneratedSourceManifest(
            run_id=request.run_id,
            workspace_dir=str(ws),
            input_checksum=request.input_checksum,
            generator_version=request.generator_version,
            reused_without_rewrite=False,
            artifacts=artifacts,
            preserved_user_files=sorted(user_files),
        )
        if not request.dry_run:
            manifest_path.write_text(
                json.dumps(manifest.model_dump(mode="json"), indent=2) + "\n",
                encoding="utf-8",
            )
        return manifest
