"""UniForge `twin` CLI subapp: Project Digital Twin scanner, status & stale diagnostics."""

from __future__ import annotations

import json as _json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from unimemory.digital_twin.models import FreshnessState, ProjectDigitalTwin
from unimemory.digital_twin.scanner import DEFAULT_IGNORE_DIRS, DigitalTwinScanner

_TWIN_IGNORE_DIRS = DEFAULT_IGNORE_DIRS | {".unigov"}

twin_app = typer.Typer(
    help="Project Digital Twin scanner, freshness status, and stale artifact diagnostics."
)
_console = Console()


def _snapshot_path(repo: Path) -> Path:
    return repo.resolve() / ".unigov" / "digital_twin.json"


def _load_cached_twin(repo: Path) -> Optional[ProjectDigitalTwin]:
    snap_file = _snapshot_path(repo)
    if not snap_file.is_file():
        return None
    try:
        return ProjectDigitalTwin.model_validate_json(snap_file.read_text(encoding="utf-8"))
    except Exception:
        return None


@twin_app.command("scan")
def twin_scan_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root to scan"),
    project_id: Optional[str] = typer.Option(None, "--project-id", help="Override project ID"),
    persist: bool = typer.Option(
        True,
        "--persist/--no-persist",
        help="Persist twin snapshot to .unigov/digital_twin.json",
    ),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON twin snapshot"),
) -> None:
    """Scan repository files and .og artifacts into a deterministic ProjectDigitalTwin."""
    previous = _load_cached_twin(repo) if persist else None
    scanner = DigitalTwinScanner(repo, project_id=project_id, ignore_dirs=_TWIN_IGNORE_DIRS)
    twin = scanner.scan(previous_twin=previous)

    if persist:
        snap_file = _snapshot_path(repo)
        snap_file.parent.mkdir(parents=True, exist_ok=True)
        snap_file.write_text(twin.model_dump_json(indent=2), encoding="utf-8")

    if json_out:
        typer.echo(twin.model_dump_json(indent=2))
        return

    delta = twin.last_delta
    delta_line = (
        f"+{len(delta.added_files)} added, ~{len(delta.modified_files)} modified, "
        f"-{len(delta.deleted_files)} deleted, ={len(delta.unchanged_files)} unchanged"
        if delta is not None
        else "n/a"
    )
    _console.print(
        Panel(
            f"[bold]Project:[/bold] {twin.project_id} | [bold]Scan #:[/bold] {twin.scan_count}\n"
            f"[bold]Root:[/bold] {twin.root_path}\n"
            f"[bold]Freshness:[/bold] {twin.freshness.value} | "
            f"[bold]Verified:[/bold] {twin.is_verified()}\n"
            f"[bold]Entities:[/bold] {len(twin.entities)} | "
            f"[bold]Relations:[/bold] {len(twin.relations)} | "
            f"[bold]Files:[/bold] {len(twin.file_hashes)}\n"
            f"[bold]Derived .og:[/bold] {len(twin.og_compatibility)} | "
            f"[bold]Delta:[/bold] {delta_line}\n"
            f"[bold]Digest:[/bold] {twin.snapshot_digest()[:16]}",
            title="UniForge Digital Twin Scan",
            border_style="green" if twin.is_verified() else "yellow",
        )
    )


@twin_app.command("status")
def twin_status_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root to inspect"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON status"),
) -> None:
    """Show Project Digital Twin freshness, entity counts, and .og compatibility summary."""
    cached = _load_cached_twin(repo)
    from_cache = cached is not None
    twin = cached if cached is not None else DigitalTwinScanner(repo, ignore_dirs=_TWIN_IGNORE_DIRS).scan()

    og_compatible = sum(1 for c in twin.og_compatibility if c.compatible)
    og_unhealthy = len(twin.og_compatibility) - og_compatible
    verified_entities = sum(1 for e in twin.entities.values() if e.is_verified)

    payload = {
        "project_id": twin.project_id,
        "root_path": twin.root_path,
        "freshness": twin.freshness.value,
        "is_verified": twin.is_verified(),
        "scan_count": twin.scan_count,
        "from_cache": from_cache,
        "snapshot_digest": twin.snapshot_digest(),
        "total_entities": len(twin.entities),
        "verified_entities": verified_entities,
        "file_count": len(twin.file_hashes),
        "deleted_files": len(twin.deleted_files),
        "og_total": len(twin.og_compatibility),
        "og_compatible": og_compatible,
        "og_stale_or_invalid": og_unhealthy,
    }

    if json_out:
        typer.echo(_json.dumps(payload, indent=2))
        return

    _console.print(
        Panel(
            f"[bold]Project:[/bold] {twin.project_id} ({'cached' if from_cache else 'live scan'})\n"
            f"[bold]Freshness:[/bold] {twin.freshness.value} | "
            f"[bold]Verified:[/bold] {twin.is_verified()}\n"
            f"[bold]Entities:[/bold] {verified_entities}/{len(twin.entities)} verified | "
            f"[bold]Files:[/bold] {len(twin.file_hashes)} active, {len(twin.deleted_files)} deleted\n"
            f"[bold]Derived .og:[/bold] {og_compatible}/{len(twin.og_compatibility)} compatible\n"
            f"[bold]Digest:[/bold] {twin.snapshot_digest()[:16]}",
            title="UniForge Digital Twin Status",
            border_style="cyan" if twin.is_verified() else "yellow",
        )
    )


@twin_app.command("stale")
def twin_stale_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root to check"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON stale report"),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Exit with code 1 if any stale or unverified artifacts are detected",
    ),
) -> None:
    """List stale, incomplete, or unverified entities and incompatible .og artifacts."""
    twin = DigitalTwinScanner(repo, ignore_dirs=_TWIN_IGNORE_DIRS).scan()

    stale_entities = [
        {
            "entity_id": e.entity_id,
            "entity_type": e.entity_type.value,
            "path": e.path,
            "freshness": e.freshness.value,
            "deleted": e.deleted,
            "is_derived": e.is_derived,
            "derived_from": e.derived_from,
        }
        for eid in sorted(twin.entities)
        for e in [twin.entities[eid]]
        if not e.is_verified
    ]

    incompatible_og = [
        c.model_dump()
        for c in twin.og_compatibility
        if not c.compatible or c.freshness != FreshnessState.CURRENT_RECONCILED
    ]

    has_issues = bool(stale_entities or incompatible_og or not twin.is_verified())
    payload = {
        "project_id": twin.project_id,
        "root_path": twin.root_path,
        "freshness": twin.freshness.value,
        "is_verified": twin.is_verified(),
        "stale_count": len(stale_entities),
        "incompatible_og_count": len(incompatible_og),
        "stale_entities": stale_entities,
        "incompatible_og": incompatible_og,
    }

    if json_out:
        typer.echo(_json.dumps(payload, indent=2))
    elif not has_issues:
        _console.print("[bold green]All Digital Twin entities and .og artifacts are CURRENT_RECONCILED.[/bold green]")
    else:
        table = Table(title=f"Digital Twin Stale / Unverified Artifacts ({len(stale_entities)})")
        table.add_column("Entity ID", style="bold cyan")
        table.add_column("Type", style="dim")
        table.add_column("Freshness", style="yellow")
        table.add_column("Derived From", style="white")
        for item in stale_entities:
            table.add_row(
                item["entity_id"],
                item["entity_type"],
                item["freshness"],
                item["derived_from"] or "-",
            )
        _console.print(table)

        if incompatible_og:
            og_table = Table(title=f"Incompatible .og Artifacts ({len(incompatible_og)})")
            og_table.add_column(".og Path", style="bold red")
            og_table.add_column("Source", style="white")
            og_table.add_column("Freshness", style="yellow")
            og_table.add_column("Reason", style="dim")
            for og in incompatible_og:
                og_table.add_row(
                    og["og_path"],
                    og.get("source_path") or "-",
                    og["freshness"],
                    og.get("reason", ""),
                )
            _console.print(og_table)

    if strict and has_issues:
        raise typer.Exit(code=1)
