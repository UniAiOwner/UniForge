"""Pydantic data models for UniForge SpecArchitect."""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class SpecAuditItem(BaseModel):
    file_path: str
    size_bytes: int
    word_count: int
    has_concrete_artifacts: bool
    has_edge_cases: bool
    has_acceptance_criteria: bool
    has_placeholders: bool
    passed: bool
    gaps: List[str] = Field(default_factory=list)
    missing_sections: List[str] = Field(default_factory=list)


class SpecDirectoryReport(BaseModel):
    plan_dir: str
    total_docs: int
    passed_docs: int
    failed_docs: int
    passed: bool
    items: List[SpecAuditItem] = Field(default_factory=list)


class FileNode(BaseModel):
    file_id: str
    path: str
    layer: str  # domain | data | presentation | di | app | test
    responsibility: str
    depends_on: List[str] = Field(default_factory=list)
    wired_to: List[str] = Field(default_factory=list)
    exports: List[str] = Field(default_factory=list)


class FileGraphBlueprint(BaseModel):
    project_name: str
    stack: str
    nodes: List[FileNode] = Field(default_factory=list)


class FileGraphAuditReport(BaseModel):
    project_name: str
    total_files: int
    passed: bool
    cycles: List[str] = Field(default_factory=list)
    layer_violations: List[str] = Field(default_factory=list)
    dangling_deps: List[str] = Field(default_factory=list)
    orphan_files: List[str] = Field(default_factory=list)
    build_waves: List[List[str]] = Field(default_factory=list)


class WiringVerificationReport(BaseModel):
    project_name: str
    repo_root: str
    total_planned: int
    existing_count: int
    missing_files: List[str] = Field(default_factory=list)
    layer_import_violations: List[str] = Field(default_factory=list)
    unwired_entrypoints: List[str] = Field(default_factory=list)
    missing_exports: List[str] = Field(default_factory=list)
    passed: bool


__all__ = [
    "FileGraphAuditReport",
    "FileGraphBlueprint",
    "FileNode",
    "SpecAuditItem",
    "SpecDirectoryReport",
    "WiringVerificationReport",
]
