"""CycloneDX 1.5 SBOM & CVE scan models owned by UniVerify."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SbomComponent(BaseModel):
    name: str
    version: str
    purl: str
    scope: str = "required"
    sha256: Optional[str] = None


class SbomReport(BaseModel):
    bom_format: str = "CycloneDX"
    spec_version: str = "1.5"
    serial_number: str
    timestamp: str
    project_name: str
    components: List[SbomComponent] = Field(default_factory=list)
    document_sha256: str = ""
    raw_document: Dict[str, Any] = Field(default_factory=dict)


class CveFinding(BaseModel):
    package_name: str
    version: str
    advisory_id: str
    severity: str = "UNKNOWN"
    summary: str = ""


class CveScanReport(BaseModel):
    status: str  # "CLEAN" | "VULNERABLE" | "UNAVAILABLE"
    scanner_used: str
    cache_fresh: bool = False
    findings: List[CveFinding] = Field(default_factory=list)
    reason: str = ""


__all__ = ["CveFinding", "CveScanReport", "SbomComponent", "SbomReport"]
