"""
UniGov 2.0 Organ 1: Universal Codebase & Architecture Cartography Engine.
Autonomously detects project tech stack, maps Clean Architecture layers (Domain, Data,
Presentation, Infrastructure), and detects layer boundary violations.
"""

import logging
import os
from enum import Enum
from pathlib import Path
from typing import Dict, List, Tuple
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class TechStackType(str, Enum):
    ANDROID_COMPOSE = "ANDROID_COMPOSE"
    NEXTJS_REACT = "NEXTJS_REACT"
    RUST_NATIVE = "RUST_NATIVE"
    PYTHON_BACKEND = "PYTHON_BACKEND"
    KOTLIN_MULTIPLATFORM = "KOTLIN_MULTIPLATFORM"
    POLYGLOT = "POLYGLOT"
    GENERIC = "GENERIC"


class ArchitectureLayer(str, Enum):
    DOMAIN = "DOMAIN"
    DATA = "DATA"
    PRESENTATION = "PRESENTATION"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    TEST = "TEST"
    UNKNOWN = "UNKNOWN"


class FileArchitectureNode(BaseModel):
    path: str
    layer: ArchitectureLayer
    detected_types: List[str] = Field(default_factory=list)
    imports: List[str] = Field(default_factory=list)
    confidence: float = 1.0


class ArchitectureMap(BaseModel):
    project_root: str
    primary_stack: TechStackType
    secondary_stacks: List[TechStackType] = Field(default_factory=list)
    total_files_scanned: int = 0
    layer_counts: Dict[str, int] = Field(default_factory=dict)
    files: List[FileArchitectureNode] = Field(default_factory=list)
    layer_violations: List[str] = Field(default_factory=list)
    entrypoints: List[str] = Field(default_factory=list)


class ArchitectureCartographer:
    """
    Analyzes repository directory structure, dependencies, and source AST to construct
    an authoritative Clean Architecture layer map.
    """

    def __init__(self, project_root: Path | str):
        self.project_root = Path(project_root).resolve()

    def detect_tech_stacks(self) -> Tuple[TechStackType, List[TechStackType]]:
        """Inspects root build manifests and file distributions."""
        detected = []

        # Android / Kotlin
        if (self.project_root / "build.gradle.kts").exists() or (self.project_root / "build.gradle").exists():
            root_content = ""
            for gradle_file in [self.project_root / "build.gradle.kts", self.project_root / "build.gradle"]:
                if gradle_file.exists():
                    root_content += gradle_file.read_text(encoding="utf-8", errors="ignore")
            if "multiplatform" in root_content:
                detected.append(TechStackType.KOTLIN_MULTIPLATFORM)
            else:
                detected.append(TechStackType.ANDROID_COMPOSE)

        # Web / Next.js / React
        pkg_json = self.project_root / "package.json"
        if pkg_json.exists():
            try:
                pkg_text = pkg_json.read_text(encoding="utf-8", errors="ignore")
                if "next" in pkg_text or "react" in pkg_text:
                    detected.append(TechStackType.NEXTJS_REACT)
            except OSError as exc:
                logger.warning("Failed to read package.json at %s: %s", pkg_json, exc)

        # Rust
        if (self.project_root / "Cargo.toml").exists():
            detected.append(TechStackType.RUST_NATIVE)

        # Python
        if (self.project_root / "pyproject.toml").exists() or (self.project_root / "requirements.txt").exists():
            detected.append(TechStackType.PYTHON_BACKEND)

        if not detected:
            return TechStackType.GENERIC, []
        primary = detected[0]
        secondary = detected[1:]
        return primary, secondary

    def classify_file(self, rel_path: Path, content: str) -> FileArchitectureNode:
        """Classifies a source file into a Clean Architecture layer based on path & contents."""
        path_str = str(rel_path).replace("\\", "/").lower()

        # Check for test files first
        if "/test" in path_str or "test_" in path_str or "_test." in path_str or "androidTest" in path_str:
            return FileArchitectureNode(
                path=str(rel_path),
                layer=ArchitectureLayer.TEST,
                confidence=1.0,
            )

        detected_types = []
        layer = ArchitectureLayer.UNKNOWN

        # 1. Presentation Layer Indicators
        if any(kw in path_str for kw in ["/ui/", "/screens/", "/views/", "/components/", "/viewmodels/", "/presentation/"]):
            layer = ArchitectureLayer.PRESENTATION
        elif "@composable" in content.lower() or "viewmodel" in content.lower() or "usestate" in content or "usereducer" in content:
            layer = ArchitectureLayer.PRESENTATION
            detected_types.append("UI_COMPONENT_OR_VIEWMODEL")

        # 2. Data Layer Indicators
        elif any(kw in path_str for kw in ["/data/", "/repository/", "/dao/", "/api/", "/network/", "/database/", "/entities/"]):
            layer = ArchitectureLayer.DATA
        elif "repositoryimpl" in content.lower() or "@dao" in content.lower() or "@entity" in content.lower() or "query(" in content.lower():
            layer = ArchitectureLayer.DATA
            detected_types.append("REPOSITORY_OR_DAO")

        # 3. Domain Layer Indicators
        elif any(kw in path_str for kw in ["/domain/", "/usecases/", "/models/", "/contracts/"]):
            layer = ArchitectureLayer.DOMAIN
        elif "usecase" in content.lower() or ("interface" in content.lower() and "repository" in content.lower()):
            layer = ArchitectureLayer.DOMAIN
            detected_types.append("DOMAIN_USECASE_OR_CONTRACT")

        # 4. Infrastructure Layer Indicators
        elif any(kw in path_str for kw in ["/di/", "/config/", "/services/", "/infrastructure/"]):
            layer = ArchitectureLayer.INFRASTRUCTURE
        elif "@module" in content.lower() or "@installin" in content.lower() or "settings" in path_str:
            layer = ArchitectureLayer.INFRASTRUCTURE
            detected_types.append("DI_OR_CONFIG")

        # Default fallback by directory position
        if layer == ArchitectureLayer.UNKNOWN:
            if "model" in path_str:
                layer = ArchitectureLayer.DOMAIN
            else:
                layer = ArchitectureLayer.INFRASTRUCTURE

        # Extract imported packages/files
        imports = []
        for line in content.splitlines():
            line_str = line.strip()
            if line_str.startswith("import "):
                tokens = line_str.replace("import ", "").replace(";", "").split()
                if tokens:
                    imports.append(tokens[0])

        return FileArchitectureNode(
            path=str(rel_path),
            layer=layer,
            detected_types=detected_types,
            imports=imports,
            confidence=0.9,
        )

    def scan(self, max_files: int = 2000) -> ArchitectureMap:
        """Scans the repository and builds the complete ArchitectureMap."""
        primary_stack, secondary_stacks = self.detect_tech_stacks()
        file_nodes: List[FileArchitectureNode] = []
        layer_counts: Dict[str, int] = {
            ArchitectureLayer.DOMAIN.value: 0,
            ArchitectureLayer.DATA.value: 0,
            ArchitectureLayer.PRESENTATION.value: 0,
            ArchitectureLayer.INFRASTRUCTURE.value: 0,
            ArchitectureLayer.TEST.value: 0,
            ArchitectureLayer.UNKNOWN.value: 0,
        }
        violations: List[str] = []
        entrypoints: List[str] = []

        valid_exts = {".kt", ".java", ".py", ".ts", ".tsx", ".rs"}
        ignored_dirs = {".git", ".gradle", "build", "node_modules", ".pytest_cache", "__pycache__", ".unigov"}

        scanned = 0
        for root, dirs, files in os.walk(self.project_root):
            dirs[:] = [d for d in dirs if d not in ignored_dirs]
            for f in files:
                ext = Path(f).suffix.lower()
                if ext in valid_exts:
                    scanned += 1
                    if scanned > max_files:
                        break
                    abs_f = Path(root) / f
                    try:
                        rel_f = abs_f.relative_to(self.project_root)
                        content = abs_f.read_text(encoding="utf-8", errors="ignore")
                        node = self.classify_file(rel_f, content)
                        file_nodes.append(node)
                        layer_counts[node.layer.value] = layer_counts.get(node.layer.value, 0) + 1

                        # Detect potential entrypoints
                        if "main(" in content or "@androidentrypoint" in content.lower() or "fun main" in content:
                            entrypoints.append(str(rel_f))

                        # Clean Architecture rule: Presentation should NOT directly import Data Implementation
                        if node.layer == ArchitectureLayer.PRESENTATION:
                            for imp in node.imports:
                                if "data.repository" in imp and "impl" in imp.lower():
                                    violations.append(
                                        f"LAYER_LEAK: Presentation file '{rel_f}' directly imports Data implementation '{imp}' bypassing Domain contract!"
                                    )
                    except Exception:
                        continue

        return ArchitectureMap(
            project_root=str(self.project_root),
            primary_stack=primary_stack,
            secondary_stacks=secondary_stacks,
            total_files_scanned=len(file_nodes),
            layer_counts=layer_counts,
            files=file_nodes,
            layer_violations=violations,
            entrypoints=entrypoints,
        )
