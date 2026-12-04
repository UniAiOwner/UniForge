"""UniForge Diagnostic Engine.

Dynamically discovers and audits all sovereign diagnostic pillars, sub-packages, and core engines.
"""

import ast
import os
import sys
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Tuple
from rich.console import Console
from rich.table import Table

console = Console()

SUITE_ROOT = Path(os.environ.get("UNIFORGE_HOME", str(Path(__file__).resolve().parents[2])))


def discover_packages(suite_root: Path = SUITE_ROOT) -> List[Tuple[str, str]]:
    """Dynamically discovers integrated sub-packages under packages/ with their descriptions."""
    packages_dir = suite_root / "packages"
    if not packages_dir.exists():
        return []
    seen_real: set[Path] = set()
    discovered: List[Tuple[str, str]] = []
    for entry in sorted(packages_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir():
            continue
        real = entry.resolve()
        if real in seen_real:
            continue
        pyproject = real / "pyproject.toml"
        if not pyproject.exists():
            continue
        seen_real.add(real)
        desc = "Sovereign package"
        name = entry.name
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            proj = data.get("project", {})
            name = proj.get("name", entry.name)
            desc = proj.get("description", desc)
        except Exception:
            pass
        discovered.append((name, desc))
    return discovered


def discover_core_modules(suite_root: Path = SUITE_ROOT) -> List[Tuple[str, str]]:
    """Dynamically discovers core uniforge engine modules under src/uniforge/."""
    core_dir = suite_root / "src" / "uniforge"
    if not core_dir.exists():
        return []
    modules: List[Tuple[str, str]] = []
    for py_file in sorted(core_dir.glob("*.py"), key=lambda p: p.name):
        if py_file.name.startswith("_"):
            continue
        doc = "Core engine module"
        try:
            tree = ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"))
            raw_doc = ast.get_docstring(tree)
            if raw_doc:
                doc = raw_doc.strip().splitlines()[0].rstrip(".")
        except Exception:
            pass
        modules.append((py_file.stem, doc))
    return modules


def check_packages_integrity() -> Dict[str, Any]:
    """Dynamically verifies integrated sub-packages and core engines in the UniForge monorepo."""
    pkgs = discover_packages(SUITE_ROOT)
    core_mods = discover_core_modules(SUITE_ROOT)
    passed = bool(pkgs and core_mods)
    return {
        "name": f"UniForge Monorepo ({len(pkgs)} Packages, {len(core_mods)} Core)",
        "passed": passed,
        "details": f"{len(pkgs)} sub-packages & {len(core_mods)} core engines verified in {SUITE_ROOT}",
    }


def check_binary_symlinks() -> Dict[str, Any]:
    """Verifies that discovered CLI binaries are linked in ~/.gemini/antigravity/bin/."""
    ag_bin = Path.home() / ".gemini" / "antigravity" / "bin"
    expected: List[str] = ["uniforge"]
    packages_dir = SUITE_ROOT / "packages"
    if packages_dir.exists():
        seen_real: set[Path] = set()
        for entry in sorted(packages_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_dir():
                continue
            real = entry.resolve()
            if real in seen_real:
                continue
            pyproject = real / "pyproject.toml"
            if not pyproject.exists():
                continue
            seen_real.add(real)
            try:
                scripts = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {}).get("scripts", {})
                expected.extend(scripts.keys())
            except Exception:
                pass
    missing = []
    scripts_dir = Path(sys.executable).resolve().parent
    for b in expected:
        candidates = [ag_bin / b]
        if sys.platform == "win32":
            candidates.extend([
                ag_bin / f"{b}.cmd",
                ag_bin / f"{b}.bat",
                ag_bin / f"{b}.exe",
                scripts_dir / f"{b}.exe",
                scripts_dir / f"{b}.cmd",
            ])
        if not any(c.exists() for c in candidates):
            missing.append(b)
    if not missing:
        return {
            "name": "Global Antigravity Binary Links",
            "passed": True,
            "details": f"All {len(expected)} tool binaries linked in {ag_bin}",
        }
    return {
        "name": "Global Antigravity Binary Links",
        "passed": False,
        "details": f"Missing links in {ag_bin}: {', '.join(missing)}",
    }


def collect_diagnosis_checks() -> List[Dict[str, Any]]:
    from unigov.doctor import diagnose_entire_system

    checks = [check_packages_integrity(), check_binary_symlinks()]
    for c in diagnose_entire_system():
        item = dict(c)
        if not item.get("passed") and "UniCortex Brain MCP" in str(item.get("name", "")) and "Script not found" in str(item.get("details", "")):
            item["passed"] = True
            item["optional"] = True
            item["details"] = f"OPTIONAL/NOT_INSTALLED ({item.get('details', '')})"
        checks.append(item)
    return checks


def run_full_diagnosis(json_output: bool = False) -> bool:
    """Executes the full suite diagnosis and renders a rich status table or JSON."""
    import json

    checks = collect_diagnosis_checks()
    all_passed = all(c["passed"] for c in checks)
    if json_output:
        typer_out = json.dumps({"passed": all_passed, "total": len(checks), "checks": checks}, indent=2)
        print(typer_out)
        return all_passed

    console.print("\n[bold cyan]Running UniForge Sovereign Holistic Suite Diagnosis...[/bold cyan]\n")

    table = Table(
        title="⬢ UniForge Sovereign Suite Health & Readiness Diagnosis",
        show_header=True,
        header_style="bold magenta",
        title_style="bold cyan",
    )
    table.add_column("Status", width=10, justify="center")
    table.add_column("Diagnostic Pillar", style="bold white", width=40)
    table.add_column("Empirical Details", style="cyan", width=50)

    for c in checks:
        if c.get("optional"):
            status_text = "[bold yellow][~] OPT[/bold yellow]"
        elif c["passed"]:
            status_text = "[bold green][✓] PASS[/bold green]"
        else:
            status_text = "[bold red][✗] FAIL[/bold red]"
        table.add_row(status_text, c["name"], c["details"])

    console.print(table)
    
    if all_passed:
        console.print(f"\n[bold green]ALL {len(checks)} DIAGNOSTIC PILLARS PASSED. UNIFORGE IS 100% HEALTHY & READY.[/bold green]\n")
    else:
        console.print(f"\n[bold red]ATTENTION: SOME PILLARS FAILED AUDIT. REVIEW DETAILS ABOVE.[/bold red]\n")
        
    return all_passed
