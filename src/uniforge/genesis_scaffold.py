"""Project skeleton scaffolding helpers for UniForge Genesis."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List

from uniforge.genesis_models import GenesisBlueprint


def write_if_allowed(
    target_dir: Path, rel_path: str, content: str, force: bool, created: List[str]
) -> None:
    base_dir = target_dir.resolve()
    dest_unres = base_dir / rel_path
    if dest_unres.is_symlink():
        raise ValueError(f"Refusing to write through symlink: {rel_path}")
    dest = dest_unres.resolve()
    if not dest.is_relative_to(base_dir):
        raise ValueError(f"Path traversal blocked: {rel_path} escapes {base_dir}")
    if dest.exists() and not force:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    created.append(rel_path)


def scaffold_python_stack(
    bp: GenesisBlueprint, target_dir: Path, slug: str, force: bool, created: List[str]
) -> None:
    is_api = bp.tech_stack.stack_id == "python_fastapi"
    deps = (
        '["fastapi>=0.115.0", "pydantic>=2.0.0", "uvicorn>=0.30.0"]'
        if is_api
        else '["typer>=0.9.0", "rich>=13.0.0", "pydantic>=2.0.0"]'
    )
    write_if_allowed(
        target_dir,
        "pyproject.toml",
        f'[build-system]\nrequires = ["setuptools>=61.0"]\nbuild-backend = "setuptools.build_meta"\n\n'
        f'[project]\nname = "{slug}"\nversion = "0.1.0"\nrequires-python = ">=3.11"\n'
        f'dependencies = {deps}\n\n[tool.setuptools.packages.find]\nwhere = ["src"]\n',
        force,
        created,
    )
    write_if_allowed(target_dir, f"src/{slug}/__init__.py", f'"""{bp.vision.project_name} package."""\n', force, created)
    write_if_allowed(
        target_dir,
        f"src/{slug}/domain/models.py",
        "from pydantic import BaseModel\n\n\n"
        + "\n\n".join(f"class {e}(BaseModel):\n    id: str\n    name: str\n" for e in bp.vision.key_entities),
        force,
        created,
    )
    write_if_allowed(target_dir, f"src/{slug}/data/__init__.py", "", force, created)
    write_if_allowed(target_dir, f"src/{slug}/main.py", 'def health() -> dict[str, str]:\n    return {"status": "ok"}\n', force, created)
    write_if_allowed(
        target_dir,
        "tests/test_smoke.py",
        f"from {slug}.main import health\n\n\ndef test_health() -> None:\n    assert health()['status'] == 'ok'\n",
        force,
        created,
    )


def scaffold_nextjs_stack(
    bp: GenesisBlueprint, target_dir: Path, slug: str, force: bool, created: List[str]
) -> None:
    write_if_allowed(
        target_dir,
        "package.json",
        json.dumps(
            {
                "name": slug.replace("_", "-"),
                "version": "0.1.0",
                "private": True,
                "scripts": {"dev": "next dev", "build": "next build", "test": "vitest run"},
            },
            indent=2,
        )
        + "\n",
        force,
        created,
    )
    write_if_allowed(
        target_dir,
        "src/domain/models.ts",
        "\n".join(f"export interface {e} {{\n  id: string;\n  name: string;\n}}\n" for e in bp.vision.key_entities),
        force,
        created,
    )
    write_if_allowed(target_dir, "src/data/repository.ts", "// Repository interfaces & persistence adapters\n", force, created)
    write_if_allowed(
        target_dir,
        "src/app/page.tsx",
        f"export default function HomePage() {{\n  return <main><h1>{bp.vision.project_name}</h1></main>;\n}}\n",
        force,
        created,
    )


def scaffold_android_stack(
    bp: GenesisBlueprint, target_dir: Path, slug: str, force: bool, created: List[str]
) -> None:
    pkg_path = f"app/src/main/java/com/app/{slug}"
    write_if_allowed(
        target_dir,
        f"{pkg_path}/domain/Models.kt",
        f"package com.app.{slug}.domain\n\n" + "\n".join(f"data class {e}(val id: String, val name: String)" for e in bp.vision.key_entities) + "\n",
        force,
        created,
    )
    write_if_allowed(target_dir, f"{pkg_path}/data/Repository.kt", f"package com.app.{slug}.data\n\n// Room DAO & offline-first repository contracts\n", force, created)
    write_if_allowed(target_dir, f"{pkg_path}/ui/MainScreen.kt", f"package com.app.{slug}.ui\n\n// Jetpack Compose Material 3 entry screen\n", force, created)
    write_if_allowed(
        target_dir,
        f"app/src/test/java/com/app/{slug}/SmokeTest.kt",
        f"package com.app.{slug}\n\nimport org.junit.Assert.assertTrue\nimport org.junit.Test\n\nclass SmokeTest {{\n    @Test fun sanity() {{ assertTrue(true) }}\n}}\n",
        force,
        created,
    )


def scaffold_skeleton(
    bp: GenesisBlueprint, target_dir: Path, force: bool = False
) -> List[str]:
    """Create portable, runnable starter folder structure for the recommended stack."""
    created: List[str] = []
    slug = re.sub(r"[^a-z0-9_]+", "_", bp.vision.project_name.lower()).strip("_") or "app"
    stack_id = bp.tech_stack.stack_id

    write_if_allowed(
        target_dir,
        "README.md",
        f"# {bp.vision.project_name}\n\n{bp.vision.raw_vision}\n\n"
        f"- **Domain:** `{bp.vision.domain}`\n"
        f"- **Stack:** `{stack_id}`\n"
        f"- **Blueprint:** `PLANNING/MASTER_ARCHITECTURE_BLUEPRINT.md`\n",
        force,
        created,
    )

    if stack_id in ("python_cli", "python_fastapi"):
        scaffold_python_stack(bp, target_dir, slug, force, created)
    elif stack_id == "nextjs_postgres":
        scaffold_nextjs_stack(bp, target_dir, slug, force, created)
    elif stack_id == "android_compose_room":
        scaffold_android_stack(bp, target_dir, slug, force, created)
    else:
        write_if_allowed(target_dir, "Cargo.toml", f'[package]\nname = "{slug}"\nversion = "0.1.0"\nedition = "2021"\n', force, created)
        write_if_allowed(target_dir, "src/main.rs", f'fn main() {{\n    println!("{bp.vision.project_name} initialized");\n}}\n', force, created)
    return created


__all__ = [
    "scaffold_android_stack",
    "scaffold_nextjs_stack",
    "scaffold_python_stack",
    "scaffold_skeleton",
    "write_if_allowed",
]
