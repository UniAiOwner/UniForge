"""UniGov 15-Dimension Architectural Documentation Suite Scaffolder."""

import json
from pathlib import Path

from unigov.scaffolder_dimensions_core import DIMENSIONS_CORE
from unigov.scaffolder_dimensions_ext import DIMENSIONS_EXT

scaffolder_path = Path(__file__).resolve()

DIMENSION_METADATA = [*DIMENSIONS_CORE, *DIMENSIONS_EXT]


def generate_scaffold_markdown(meta: dict, project_name: str, sub_doc: dict | None = None) -> str:
    """Render a markdown specification document for a dimension or sub-document."""
    title = sub_doc["title"] if sub_doc else meta["title"]
    filename = sub_doc["filename"] if sub_doc else meta.get("filename", "SPEC.md")
    description = sub_doc["description"] if sub_doc else meta["description"]
    invariants = sub_doc.get("invariants", []) if sub_doc else meta.get("invariants", [])

    invariants_blocks = ""
    for inv in invariants:
        invariants_blocks += f"""
<!-- UNIGOV_INVARIANT_START -->
{json.dumps(inv, indent=2)}
<!-- UNIGOV_INVARIANT_END -->
"""

    return f"""# 📑 {filename} — {title}
**Project:** {project_name}  
**Dimension:** `{meta.get('folder_name', meta['title'])}`  
**Architectural Layer:** `{meta['layer']}`  
**Standard Version:** 2026 SOTA Modular Production Specification

---

## 🎯 1. Overview & Objective
{description}

---

## 🔒 2. Architectural Invariants (Machine-Executable Contracts)
The following invariant blocks are machine-compiled and enforced by `unigov` during build and commit phases:
{invariants_blocks or "*No automated machine invariants currently active for this section.*"}

---

## 📝 3. Detailed Specification & Production Implementation Rules
*(Fill out specific project domain schemas, FSM state tables, or hardware contracts below)*

### Core Invariants:
1. All changes must pass verified CI/CD gates before merging.
2. Zero shortcut implementations (Law-000).
3. Zero silent error suppression.

---
*Created automatically by UniGov v0.6.0 Modular Scaffolder*
"""


def scaffold_documentation_suite(
    target_dir: Path,
    project_name: str = "Enterprise Mobile OS",
    overwrite: bool = False,
    modular: bool = True,
) -> list:
    """Generates the full 15-dimension architectural documentation suite.

    When modular=True (default), generates 15 dedicated folders with deep sub-documents.
    When modular=False, generates 15 flat files for backwards compatibility.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    created_files = []

    for meta in DIMENSION_METADATA:
        if modular and "folder_name" in meta:
            folder_path = target_dir / meta["folder_name"]
            folder_path.mkdir(parents=True, exist_ok=True)

            # 1. Create INDEX.md inside folder
            index_path = folder_path / "INDEX.md"
            if not index_path.exists() or overwrite:
                sub_docs_list = "\n".join(
                    f"- [{sd['filename']}](./{sd['filename']}): {sd['title']}"
                    for sd in meta.get("sub_documents", [])
                )
                index_content = f"""# 📁 {meta['folder_name']} — {meta['title']}
**Project:** {project_name}  
**Architectural Layer:** `{meta['layer']}`  
**Dimension Overview:** {meta['description']}

---

### 📑 Modular Specifications in this Dimension:
{sub_docs_list}

---
*UniGov v0.6.0 Modular Architecture Index*
"""
                index_path.write_text(index_content, encoding="utf-8")
                created_files.append(index_path)

            # 2. Create sub-documents inside folder
            for sub_doc in meta.get("sub_documents", []):
                file_path = folder_path / sub_doc["filename"]
                if file_path.exists() and not overwrite:
                    continue
                content = generate_scaffold_markdown(meta, project_name, sub_doc=sub_doc)
                file_path.write_text(content, encoding="utf-8")
                created_files.append(file_path)
        else:
            file_path = target_dir / meta["filename"]
            if file_path.exists() and not overwrite:
                continue
            content = generate_scaffold_markdown(meta, project_name)
            file_path.write_text(content, encoding="utf-8")
            created_files.append(file_path)

    return created_files


__all__ = [
    "DIMENSION_METADATA",
    "generate_scaffold_markdown",
    "scaffold_documentation_suite",
    "scaffolder_path",
]
