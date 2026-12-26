"""
Shared CLI helpers for UPIS Typer commands.
"""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from unimemory.project_intelligence.registry import ProjectRegistry, validate_project_id

console = Console()


def open_project(project_id: str, storage: Path):
    """Validate project_id, open registry, and return `(pid, reg, engine)`."""
    pid = validate_project_id(project_id)
    reg = ProjectRegistry(storage_root=storage)
    proj = reg.get_project(pid)
    if not proj:
        typer.echo(json.dumps({"error": f"Project '{pid}' is not registered in '{storage}'."}))
        raise typer.Exit(code=2)
    return pid, reg, reg.open_project_engine(pid)


__all__ = ["console", "open_project"]
