"""Pydantic report models for UniForge AndroidEngine."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class ToolchainInfo(BaseModel):
    java_home: Optional[str] = None
    java_version: Optional[str] = None
    android_home: Optional[str] = None
    adb_path: Optional[str] = None
    gradlew_path: Optional[str] = None
    ready: bool = False


class GradleErrorItem(BaseModel):
    category: str
    file_path: Optional[str] = None
    line: Optional[int] = None
    message: str
    fix_hint: str = ""


class ComplianceViolation(BaseModel):
    rule_id: str
    severity: str = "ERROR"
    file_path: str
    message: str


class AndroidComplianceReport(BaseModel):
    repo_root: str
    passed: bool
    compile_sdk: Optional[int] = None
    target_sdk: Optional[int] = None
    violations: List[ComplianceViolation] = Field(default_factory=list)


class AndroidBuildReport(BaseModel):
    repo_root: str
    task: str
    passed: bool
    exit_code: int
    duration_sec: float
    apk_path: Optional[str] = None
    errors: List[GradleErrorItem] = Field(default_factory=list)
    raw_tail: str = ""


class AdbQaReport(BaseModel):
    device_serial: Optional[str] = None
    apk_path: str
    installed: bool = False
    launched: bool = False
    crash_lines: List[str] = Field(default_factory=list)
    screenshot_path: Optional[str] = None
    touch_target_violations: List[str] = Field(default_factory=list)
    passed: bool = False
    message: str = ""


class UiAuditReport(BaseModel):
    device_serial: Optional[str] = None
    screenshot_path: Optional[str] = None
    dump_xml_path: Optional[str] = None
    density_dpi: int = 420
    clickable_count: int = 0
    touch_target_violations: List[str] = Field(default_factory=list)
    overlap_violations: List[str] = Field(default_factory=list)
    passed: bool = False
    message: str = ""


class BuildHealReport(BaseModel):
    repo_root: str
    task: str
    attempts: int
    healed: bool
    rolled_back: bool = False
    initial_error_count: int
    final_error_count: int
    message: str = ""


class ReleaseCheckReport(BaseModel):
    repo_root: str
    minify_enabled: bool = False
    google_services_gitignored: bool = True
    artifact_path: Optional[str] = None
    artifact_size_mb: Optional[float] = None
    violations: List[str] = Field(default_factory=list)
    passed: bool = False


__all__ = [
    "AdbQaReport",
    "AndroidBuildReport",
    "AndroidComplianceReport",
    "BuildHealReport",
    "ComplianceViolation",
    "GradleErrorItem",
    "ReleaseCheckReport",
    "ToolchainInfo",
    "UiAuditReport",
]
