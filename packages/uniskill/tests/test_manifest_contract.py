"""Wave 1 Invariant Tests: `uniskill.contracts.manifest`."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from uniskill.contracts.manifest import (
    ProvenanceRecord,
    SkillManifest,
    validate_semver,
    validate_skill_id,
)


def test_validate_skill_id_and_semver_reject_invalid() -> None:
    assert validate_skill_id("uniskill_audit-1") == "uniskill_audit-1"
    assert validate_semver("2.0.1-rc.1+build7") == "2.0.1-rc.1+build7"

    with pytest.raises(ValueError):
        validate_skill_id("Invalid_Caps")
    with pytest.raises(ValueError):
        validate_semver("v1.0")


def test_skill_manifest_contract_requires_capabilities_and_provenance() -> None:
    prov = ProvenanceRecord(
        source_repo="https://github.com/UniAiOwner/UniForge-2.0",
        source_revision="2d4e868",
        publisher_id="uniai-core",
    )
    manifest = SkillManifest(
        skill_id="uniforge-core",
        name="UniForge Core",
        version="2.0.0",
        description="Deterministic governance & verification skill",
        author="Shoeb Ahmad",
        publisher="UniAI",
        capabilities=["verify", "evolve"],
        provenance=prov,
    )
    assert manifest.schema_version == "1.0.0"
    assert manifest.resource_requirements.max_memory_mb == 512

    with pytest.raises(ValidationError):
        SkillManifest(
            skill_id="uniforge-core",
            name="UniForge Core",
            version="2.0.0",
            description="Empty capabilities rejected",
            author="Shoeb Ahmad",
            publisher="UniAI",
            capabilities=["   "],
            provenance=prov,
        )
