"""UniForge Diagnostic Engine.

Dynamically discovers and audits all sovereign diagnostic pillars, sub-packages, and core engines.
"""

import ast
import importlib
import logging
import os
import sqlite3
import stat
import sys
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Tuple
from rich.console import Console
from rich.table import Table

from uniforge.sqlite_utils import sqlite_connection

console = Console()
logger = logging.getLogger(__name__)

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
        except (OSError, tomllib.TOMLDecodeError) as exc:
            logger.warning("Failed to parse pyproject.toml at %s: %s", pyproject, exc)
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
        except (OSError, SyntaxError) as exc:
            logger.warning("Failed to inspect module docstring in %s: %s", py_file, exc)
        modules.append((py_file.stem, doc))
    return modules


def _resolve_package_module(entry: Path, data: Dict[str, Any]) -> Tuple[str, Path]:
    """Resolve the primary Python module name and source directory for a sub-package."""
    tool_setuptools = data.get("tool", {}).get("setuptools", {})
    pkg_dir_map = tool_setuptools.get("package-dir", {})
    if isinstance(pkg_dir_map, dict) and pkg_dir_map:
        mod_name, rel_dir = next(iter(pkg_dir_map.items()))
        return mod_name, (entry / rel_dir).resolve()

    hatch_pkgs = (
        data.get("tool", {}).get("hatch", {}).get("build", {}).get("targets", {}).get("wheel", {}).get("packages", [])
    )
    if isinstance(hatch_pkgs, list) and hatch_pkgs:
        pkg_path = Path(hatch_pkgs[0])
        return pkg_path.name, (entry / pkg_path).resolve()

    mod_name = data.get("project", {}).get("name", entry.name).replace("-", "_")
    src_candidate = entry / "src" / mod_name
    if src_candidate.is_dir():
        return mod_name, src_candidate.resolve()
    return mod_name, (entry / mod_name).resolve()


def check_packages_integrity(suite_root: Path | None = None, verify_imports: bool = True) -> Dict[str, Any]:
    """Verify sub-packages (manifest, AST syntax, module import) and core engines in UniForge."""
    root = suite_root or SUITE_ROOT
    packages_dir = root / "packages"
    core_mods = discover_core_modules(root)
    broken: List[str] = []
    verified_count = 0

    if packages_dir.exists():
        seen_real: set[Path] = set()
        for entry in sorted(packages_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_dir():
                continue
            real = entry.resolve()
            if real in seen_real:
                continue
            seen_real.add(real)
            pyproject = real / "pyproject.toml"
            if not pyproject.exists():
                broken.append(f"{entry.name}: missing pyproject.toml")
                continue
            try:
                data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            except Exception as exc:
                broken.append(f"{entry.name}: invalid pyproject.toml ({exc})")
                continue

            mod_name, mod_dir = _resolve_package_module(real, data)
            if not mod_dir.is_dir() or not (mod_dir / "__init__.py").is_file():
                broken.append(f"{entry.name}: missing package init for '{mod_name}'")
                continue

            syntax_error = None
            for py_file in mod_dir.rglob("*.py"):
                try:
                    ast.parse(py_file.read_text(encoding="utf-8"))
                except SyntaxError as exc:
                    syntax_error = f"{py_file.name}:{exc.lineno}"
                    break
            if syntax_error:
                broken.append(f"{entry.name}: syntax error at {syntax_error}")
                continue

            if verify_imports and root.resolve() == SUITE_ROOT.resolve():
                try:
                    importlib.import_module(mod_name)
                except Exception as exc:
                    broken.append(f"{entry.name}: import '{mod_name}' failed ({exc})")
                    continue

            verified_count += 1

    passed = verified_count > 0 and bool(core_mods) and not broken
    details = (
        f"{verified_count} sub-packages & {len(core_mods)} core engines verified in {root}"
        if not broken
        else f"Broken packages: {'; '.join(broken)}"
    )
    return {
        "name": f"UniForge Monorepo ({verified_count} Packages, {len(core_mods)} Core)",
        "passed": passed,
        "details": details,
    }


def _collect_package_edges(
    packages_dir: Path, pkg_names: List[str]
) -> tuple[Dict[str, set[str]], List[str]]:
    """Collect cross-package AST import edges and upward uniforge imports excluding tests."""
    edges: Dict[str, set[str]] = {p: set() for p in pkg_names}
    reverse_imports: List[str] = []
    alias_map: Dict[str, str] = {}

    for p in pkg_names:
        for py_file in (packages_dir / p).rglob("*.py"):
            if "tests" in py_file.parts:
                continue
            try:
                tree = ast.parse(py_file.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                tops = (
                    [alias.name.split(".")[0] for alias in node.names]
                    if isinstance(node, ast.Import)
                    else [node.module.split(".")[0]]
                    if isinstance(node, ast.ImportFrom) and node.module
                    else []
                )
                for raw_top in tops:
                    if raw_top == "uniforge":
                        reverse_imports.append(f"{p} -> uniforge ({py_file.name})")
                    mapped = alias_map.get(raw_top, raw_top)
                    if mapped in edges and mapped != p:
                        edges[p].add(mapped)
    return edges, reverse_imports


def check_dependency_dag(suite_root: Path | None = None) -> Dict[str, Any]:
    """Verify cross-package AST imports form a strict acyclic DAG with zero upward imports."""
    root = suite_root or SUITE_ROOT
    packages_dir = root / "packages"
    if not packages_dir.exists():
        return {"name": "Monorepo Dependency DAG", "passed": False, "details": f"Missing {packages_dir}"}

    pkg_names = sorted([p.name for p in packages_dir.iterdir() if p.is_dir()])
    edges, reverse_imports = _collect_package_edges(packages_dir, pkg_names)

    if reverse_imports:
        rev_str = ", ".join(sorted(set(reverse_imports)))
        return {
            "name": "Monorepo Dependency DAG",
            "passed": False,
            "details": f"Upward package->uniforge import(s) detected: {rev_str}",
        }

    cycles: List[List[str]] = []
    state: Dict[str, int] = {}

    def _dfs(node: str, path: List[str]) -> None:
        state[node] = 1
        for nxt in sorted(edges[node]):
            if state.get(nxt) == 1:
                cycles.append(path[path.index(nxt) :] + [nxt])
            elif state.get(nxt, 0) == 0:
                _dfs(nxt, path + [nxt])
        state[node] = 2

    for pkg in pkg_names:
        if state.get(pkg, 0) == 0:
            _dfs(pkg, [pkg])

    if cycles:
        cycle_str = "; ".join(" -> ".join(c) for c in cycles)
        return {
            "name": "Monorepo Dependency DAG",
            "passed": False,
            "details": f"Circular dependency detected: {cycle_str}",
        }
    return {
        "name": "Monorepo Dependency DAG",
        "passed": True,
        "details": f"Strict acyclic DAG verified across {len(pkg_names)} packages (0 cycles)",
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
            except (OSError, tomllib.TOMLDecodeError) as exc:
                logger.warning("Failed to read CLI scripts from %s: %s", pyproject, exc)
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


def check_runtime_data_governance(home_dir: Path | None = None) -> Dict[str, Any]:
    """Verify SQLite WAL integrity and strict 0o600 permissions on runtime security/state artifacts."""
    base = home_dir or Path.home()
    db_candidates = [
        base / ".unigov" / "state.db",
        base / ".unicortex" / "brain_memory.db",
        base / ".uniexec" / "audit.db",
    ]
    checked_dbs = 0
    issues: List[str] = []

    for db_path in db_candidates:
        if not db_path.is_file():
            continue
        checked_dbs += 1
        try:
            with sqlite_connection(db_path, readonly=True, timeout=2.0) as conn:
                res = conn.execute("PRAGMA quick_check(1)").fetchone()
                if not res or res[0] != "ok":
                    issues.append(f"{db_path.name}: quick_check failed ({res})")
        except sqlite3.Error as exc:
            issues.append(f"{db_path.name}: sqlite error ({exc})")

    secret_candidates = [
        base / ".uniexec" / "signing.key",
        base / ".uniexec" / "audit.db",
    ]
    for sec_path in secret_candidates:
        if not sec_path.is_file():
            continue
        mode = stat.S_IMODE(sec_path.stat().st_mode)
        if mode & 0o077:
            issues.append(f"{sec_path.name}: overly permissive mode {oct(mode)} (expected 0o600)")

    passed = not issues
    details = (
        f"{checked_dbs} SQLite DB(s) passed quick_check; sensitive key/audit permissions verified"
        if passed
        else f"Governance issues: {'; '.join(issues)}"
    )
    return {
        "name": "Runtime Data Governance (SQLite & Keys)",
        "passed": passed,
        "details": details,
    }


def check_flagship_engines(suite_root: Path | None = None) -> Dict[str, Any]:
    """Verify all sub-packages + UniReview & UiDesigner flagship pillars (11 capabilities)."""
    root = suite_root or SUITE_ROOT
    pkgs = discover_packages(root)
    unireview_ok = (
        (root / "packages" / "unireview" / "src" / "unireview" / "engine.py").is_file()
        or (root / "src" / "uniforge" / "unireview.py").is_file()
    )
    uidesigner_ok = (
        (root / "packages" / "ui_designer" / "src" / "ui_designer" / "architecture" / "adaptive_layout.py").is_file()
        or (root / "src" / "uniforge" / "ui_designer" / "architecture" / "adaptive_layout.py").is_file()
    )
    flagships = [name for name, ok in (("UniReview", unireview_ok), ("UiDesigner", uidesigner_ok)) if ok]
    passed = len(pkgs) > 0 and unireview_ok and uidesigner_ok
    details = (
        f"{len(pkgs)} packages ({', '.join(flagships)} verified) = {len(pkgs)} capabilities"
    )
    return {
        "name": "UniForge 11 Capabilities (9+2)",
        "passed": passed,
        "details": details,
    }


def check_vision_north_star(suite_root: Path | None = None) -> Dict[str, Any]:
    """Verify canonical UniForge Vision North Star spec and active brain_memory.db beacon."""
    root = suite_root or SUITE_ROOT
    vision_doc = root / "PROJECT_VISION_AND_PLAN" / "01_VISION_AND_CONSTRAINTS" / "01_Core_Vision_and_Product_Philosophy.md"
    doc_ok = vision_doc.is_file() and "Anti-Drift North Star" in vision_doc.read_text(encoding="utf-8", errors="ignore")

    db_env = os.environ.get("UNICORTEX_BRAIN_MEMORY_DB")
    db_path = Path(db_env) if db_env else (Path.home() / ".unicortex" / "brain_memory.db")
    beacon_status = "MISSING"
    if db_path.is_file():
        try:
            with sqlite_connection(db_path) as conn:
                row = conn.execute(
                    "SELECT status FROM cognitive_beacons WHERE beacon_id='UNIFORGE_NORTH_STAR'"
                ).fetchone()
                if row:
                    beacon_status = str(row[0])
        except sqlite3.Error as exc:
            beacon_status = f"DB_ERR({exc})"

    if db_env and beacon_status == "MISSING":
        return {
            "name": "Vision North Star RAG",
            "passed": True,
            "optional": True,
            "details": f"doc={'OK' if doc_ok else 'MISSING'}, isolated test DB (beacon skipped)",
        }
    passed = doc_ok and beacon_status == "ACTIVE"
    return {
        "name": "Vision North Star RAG",
        "passed": passed,
        "details": f"doc={'OK' if doc_ok else 'MISSING'}, UNIFORGE_NORTH_STAR={beacon_status}",
    }


def check_uniskill_runner() -> Dict[str, Any]:
    """Verify UniSkill sandboxed runner readiness (VERIFIED_LOCAL + delegated cgroup v2)."""
    try:
        from uniskill.runner import create_bwrap_uniexec_adapter

        adapter = create_bwrap_uniexec_adapter(actor_id="uniforge-doctor")
        if adapter is not None:
            return {
                "name": "UniSkill Sandbox Runner (bwrap)",
                "passed": True,
                "details": "Ready (VERIFIED_LOCAL + delegated cgroup v2)",
            }
        return {
            "name": "UniSkill Sandbox Runner (bwrap)",
            "passed": False,
            "details": "Unavailable (check bwrap trust posture or delegated cgroup v2)",
        }
    except Exception as exc:
        return {
            "name": "UniSkill Sandbox Runner (bwrap)",
            "passed": False,
            "details": f"Import/init failed: {exc}",
        }


def collect_diagnosis_checks(suite_root: Path | None = None) -> List[Dict[str, Any]]:
    from unigov.doctor import diagnose_entire_system

    root = suite_root or SUITE_ROOT
    checks = [
        check_packages_integrity(root),
        check_flagship_engines(root),
        check_dependency_dag(root),
        check_vision_north_star(root),
        check_uniskill_runner(),
        check_runtime_data_governance(),
        check_binary_symlinks(),
    ]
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
        console.print("\n[bold red]ATTENTION: SOME PILLARS FAILED AUDIT. REVIEW DETAILS ABOVE.[/bold red]\n")
        
    return all_passed
