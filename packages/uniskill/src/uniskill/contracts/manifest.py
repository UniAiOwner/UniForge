"""WS-03: Canonical Skill Manifest, Integrity, and Provenance Contracts."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

CANONICAL_SKILL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,127}$")
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)


def validate_skill_id(skill_id: str) -> str:
    value = skill_id.strip() if isinstance(skill_id, str) else ""
    if not CANONICAL_SKILL_ID_RE.match(value):
        raise ValueError(
            f"Invalid canonical skill_id '{skill_id}': must match {CANONICAL_SKILL_ID_RE.pattern}"
        )
    return value


def validate_semver(version: str) -> str:
    value = version.strip() if isinstance(version, str) else ""
    if not SEMVER_RE.match(value):
        raise ValueError(f"Invalid SemVer '{version}': must follow MAJOR.MINOR.PATCH[-pre][+build]")
    return value


class SkillDependency(BaseModel):
    skill_id: str
    version_constraint: str = Field(..., min_length=1)

    @field_validator("skill_id")
    @classmethod
    def _check_skill_id(cls, v: str) -> str:
        return validate_skill_id(v)


class ResourceRequirements(BaseModel):
    max_memory_mb: int = Field(default=512, gt=0)
    max_cpu_seconds: int = Field(default=30, gt=0)
    network_required: bool = False


class ProvenanceRecord(BaseModel):
    source_repo: str = Field(..., min_length=1)
    source_revision: str = Field(..., min_length=1)
    publisher_id: str = Field(..., min_length=1)
    source_type: str = "git"
    source_digest: Optional[str] = None
    published_at: Optional[str] = None
    signature: Optional[str] = None
    signature_algorithm: str = "ed25519"
    signing_key_id: Optional[str] = None
    attestation_id: Optional[str] = None


class SkillManifest(BaseModel):
    """Canonical enforceable Skill Manifest Contract (WS-03)."""

    schema_version: str = "1.0.0"
    skill_id: str
    name: str = Field(..., min_length=2, max_length=128)
    version: str
    description: str = Field(..., min_length=3, max_length=2000)
    author: str = Field(..., min_length=1)
    publisher: str = Field(..., min_length=1)
    capabilities: List[str] = Field(..., min_length=1)
    dependencies: List[SkillDependency] = Field(default_factory=list)
    runtime_requirements: Dict[str, Any] = Field(default_factory=dict)
    min_uniskill_api: str = "2026.1.0"
    required_permissions: List[str] = Field(default_factory=list)
    resource_requirements: ResourceRequirements = Field(default_factory=ResourceRequirements)
    artifact_format: str = "skill-dir-v1"
    provenance: ProvenanceRecord

    @field_validator("skill_id")
    @classmethod
    def _check_skill_id(cls, v: str) -> str:
        return validate_skill_id(v)

    @field_validator("version", "min_uniskill_api", "schema_version")
    @classmethod
    def _check_semver(cls, v: str) -> str:
        return validate_semver(v)

    @field_validator("capabilities")
    @classmethod
    def _check_capabilities(cls, v: List[str]) -> List[str]:
        cleaned = [c.strip() for c in v if isinstance(c, str) and c.strip()]
        if not cleaned:
            raise ValueError("Manifest must declare at least one non-empty capability.")
        return cleaned


class ArtifactDigest(BaseModel):
    """Complete skill artifact digest covering all files inside the skill directory."""

    algorithm: str = "sha256"
    digest_version: str = "v1"
    root_digest: str
    file_digests: Dict[str, str]


class ManifestVerificationResult(BaseModel):
    valid: bool
    manifest_digest: str
    artifact_digest: Optional[str] = None
    errors: List[str] = Field(default_factory=list)


def canonicalize_manifest(manifest: SkillManifest) -> str:
    """Produces deterministic canonical JSON representation of a SkillManifest."""
    payload = manifest.model_dump(mode="json")
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_manifest_digest(manifest: SkillManifest) -> str:
    """Computes SHA-256 digest of the canonical manifest serialization."""
    canonical = canonicalize_manifest(manifest)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_artifact_digest(
    skill_dir: Path,
    ignore_names: tuple[str, ...] = ("__pycache__", ".DS_Store"),
) -> ArtifactDigest:
    """Computes deterministic SHA-256 over every executable and config asset in skill_dir."""
    if not skill_dir.exists() or not skill_dir.is_dir():
        raise FileNotFoundError(f"Skill artifact directory not found: {skill_dir}")

    file_digests: Dict[str, str] = {}
    for path in sorted(skill_dir.rglob("*")):
        if any(part in ignore_names for part in path.parts):
            continue
        if path.is_file():
            rel = path.relative_to(skill_dir).as_posix()
            hasher = hashlib.sha256()
            with path.open("rb") as fh:
                for chunk in iter(lambda: fh.read(65536), b""):
                    hasher.update(chunk)
            file_digests[rel] = hasher.hexdigest()

    if not file_digests:
        raise ValueError(f"Skill artifact directory contains no files: {skill_dir}")

    combined = json.dumps(file_digests, sort_keys=True, separators=(",", ":"))
    root_digest = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ArtifactDigest(root_digest=root_digest, file_digests=file_digests)


def verify_manifest_and_artifact(
    manifest: SkillManifest,
    skill_dir: Path,
    expected_artifact_digest: str,
    signature_verifier: Optional[Callable[[SkillManifest, str], bool]] = None,
) -> ManifestVerificationResult:
    """Verifies manifest digest, complete artifact digest, and optional signature."""
    errors: List[str] = []
    manifest_digest = compute_manifest_digest(manifest)
    artifact_digest_str: Optional[str] = None

    try:
        artifact = compute_artifact_digest(skill_dir)
        artifact_digest_str = artifact.root_digest
        if artifact.root_digest != expected_artifact_digest:
            errors.append(
                f"Artifact digest mismatch: expected {expected_artifact_digest[:12]}, "
                f"got {artifact.root_digest[:12]}"
            )
    except Exception as exc:
        errors.append(f"Artifact digest calculation failed: {exc}")

    if signature_verifier is not None and artifact_digest_str is not None:
        try:
            if not signature_verifier(manifest, artifact_digest_str):
                errors.append("Provenance signature verification failed.")
        except Exception as exc:
            errors.append(f"Signature verifier error: {exc}")

    return ManifestVerificationResult(
        valid=len(errors) == 0,
        manifest_digest=manifest_digest,
        artifact_digest=artifact_digest_str,
        errors=errors,
    )
