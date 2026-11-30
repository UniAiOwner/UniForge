"""UniForge / UniGov Researcher: Stack Introspection, Deprecation Audit & Latest-Standards Reporter."""

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from rich.console import Console
from rich.table import Table

console = Console()

_IGNORE_DIRS = {".git", "node_modules", "build", ".gradle", "__pycache__", ".venv", "venv", "dist", ".idea"}


def _iter_manifests(root: Path, filenames: set[str]) -> List[Path]:
    found: List[Path] = []
    for dirpath, dirnames, files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _IGNORE_DIRS and not d.startswith(".")]
        for fname in files:
            if fname in filenames:
                found.append(Path(dirpath) / fname)
    return sorted(found)


def scan_project_stack(project_root: Path) -> Dict[str, Any]:
    """Scan Android Gradle, Python, and Node manifests to extract current versions and plugins."""
    root = Path(project_root).resolve()
    android_modules: List[Dict[str, Any]] = []
    python_deps: Dict[str, str] = {}
    node_deps: Dict[str, str] = {}

    for gf in _iter_manifests(root, {"build.gradle.kts", "build.gradle"}):
        text = gf.read_text(encoding="utf-8", errors="ignore")
        rel = str(gf.relative_to(root))
        compile_m = re.search(r"compileSdk\s*=?\s*(\d+)", text)
        target_m = re.search(r"targetSdk\s*=?\s*(\d+)", text)
        java_m = re.search(r"JavaVersion\.VERSION_(\d+)", text)
        if not (compile_m or target_m or "com.android." in text):
            continue
        android_modules.append(
            {
                "manifest": rel,
                "compileSdk": int(compile_m.group(1)) if compile_m else None,
                "targetSdk": int(target_m.group(1)) if target_m else None,
                "java": int(java_m.group(1)) if java_m else None,
                "uses_kapt": "kotlin-kapt" in text or "kapt(" in text,
                "uses_ksp": "com.google.devtools.ksp" in text or "ksp(" in text,
                "uses_hilt": "dagger.hilt" in text or "hilt-android" in text,
                "uses_safetynet": "safetynet" in text.lower(),
                "release_minify_disabled": bool(re.search(r"release\s*\{[^}]*isMinifyEnabled\s*=\s*false", text, re.DOTALL)),
            }
        )

    for rf in _iter_manifests(root, {"requirements.txt"}):
        for line in rf.read_text(encoding="utf-8", errors="ignore").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            m = re.match(r"^([A-Za-z0-9_.-]+)(?:\[.*?\])?\s*(?:==|>=|~=)\s*([0-9][A-Za-z0-9_.-]*)", stripped)
            if m:
                python_deps[m.group(1).lower()] = m.group(2)

    for pf in _iter_manifests(root, {"package.json"}):
        try:
            data = json.loads(pf.read_text(encoding="utf-8", errors="ignore"))
        except ValueError:
            continue
        for section in ("dependencies", "devDependencies"):
            for k, v in (data.get(section) or {}).items():
                if isinstance(v, str):
                    node_deps[k.lower()] = v.lstrip("^~>= ")

    return {
        "project_root": str(root),
        "android_modules": android_modules,
        "python_deps": python_deps,
        "node_deps": node_deps,
    }


def _fetch_pypi_latest(pkg: str, timeout: float = 3.0) -> Optional[str]:
    try:
        req = urllib.request.Request(f"https://pypi.org/pypi/{pkg}/json", headers={"User-Agent": "UniForge-Researcher/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("info", {}).get("version")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    return None


def _fetch_npm_latest(pkg: str, timeout: float = 3.0) -> Optional[str]:
    try:
        req = urllib.request.Request(f"https://registry.npmjs.org/{pkg}/latest", headers={"User-Agent": "UniForge-Researcher/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("version")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    return None


def _parse_ver_tuple(ver: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", ver)
    return tuple(int(p) for p in parts[:3]) if parts else (0,)


def audit_latest_standards(stack: Dict[str, Any], online: bool = False) -> List[Dict[str, str]]:
    """Evaluate stack against 2026 SOTA baselines and optional live PyPI/npm registries."""
    findings: List[Dict[str, str]] = []

    for mod in stack.get("android_modules", []):
        mname = mod["manifest"]
        if mod.get("uses_kapt"):
            findings.append(
                {
                    "area": mname,
                    "severity": "HIGH",
                    "current": "kotlin-kapt",
                    "target": "KSP2 (com.google.devtools.ksp)",
                    "recommendation": "Migrate kotlin-kapt to KSP2 for Kotlin 2.x compatibility and 2x faster builds.",
                }
            )
        tsdk = mod.get("targetSdk")
        if tsdk is not None and tsdk < 35:
            findings.append(
                {
                    "area": mname,
                    "severity": "HIGH",
                    "current": f"targetSdk {tsdk}",
                    "target": "targetSdk 35+ (Android 15/16)",
                    "recommendation": "Upgrade compileSdk & targetSdk to 35+ with edge-to-edge compliance.",
                }
            )
        java_v = mod.get("java")
        if java_v is not None and java_v < 21:
            findings.append(
                {
                    "area": mname,
                    "severity": "MEDIUM",
                    "current": f"Java {java_v}",
                    "target": "Java 21 LTS",
                    "recommendation": "Standardize sourceCompatibility/jvmTarget to Java 21.",
                }
            )
        if mod.get("uses_safetynet"):
            findings.append(
                {
                    "area": mname,
                    "severity": "HIGH",
                    "current": "SafetyNet",
                    "target": "Play Integrity API",
                    "recommendation": "Replace deprecated SafetyNet attestation with Play Integrity API.",
                }
            )
        if mod.get("release_minify_disabled"):
            findings.append(
                {
                    "area": mname,
                    "severity": "MEDIUM",
                    "current": "isMinifyEnabled = false (release)",
                    "target": "R8 isMinifyEnabled = true",
                    "recommendation": "Enable R8 minification & shrinkResources in release builds.",
                }
            )

    py_baselines = {"fastapi": "0.115.0", "pydantic": "2.10.0", "sqlalchemy": "2.0.35", "firebase-admin": "6.6.0"}
    for pkg, ver in stack.get("python_deps", {}).items():
        latest = _fetch_pypi_latest(pkg) if online else None
        target = latest or py_baselines.get(pkg)
        if target and _parse_ver_tuple(ver) < _parse_ver_tuple(target):
            findings.append(
                {
                    "area": f"python:{pkg}",
                    "severity": "MEDIUM",
                    "current": ver,
                    "target": target,
                    "recommendation": f"Upgrade {pkg} from {ver} to {target} for latest security & performance fixes.",
                }
            )

    node_baselines = {"next": "15.0.0", "react": "19.0.0", "typescript": "5.6.0"}
    for pkg, ver in stack.get("node_deps", {}).items():
        latest = _fetch_npm_latest(pkg) if online else None
        target = latest or node_baselines.get(pkg)
        if target and _parse_ver_tuple(ver) < _parse_ver_tuple(target):
            findings.append(
                {
                    "area": f"npm:{pkg}",
                    "severity": "MEDIUM",
                    "current": ver,
                    "target": target,
                    "recommendation": f"Upgrade {pkg} from {ver} to {target}.",
                }
            )

    return findings


def run_research(
    project_root: Path = Path("."),
    topic: Optional[str] = None,
    online: bool = False,
    write_report: bool = True,
) -> Dict[str, Any]:
    """Run stack & latest-standards research and optionally write PLANNING/RESEARCH_LATEST_STANDARDS.md."""
    root = Path(project_root).resolve()
    stack = scan_project_stack(root)
    findings = audit_latest_standards(stack, online=online)

    report_path: Optional[Path] = None
    if write_report:
        planning_dir = root / "PLANNING"
        planning_dir.mkdir(parents=True, exist_ok=True)
        report_path = planning_dir / "RESEARCH_LATEST_STANDARDS.md"
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            f"# Latest Standards Research Report — {root.name}",
            "",
            f"- **Generated**: {now}",
            f"- **Mode**: {'Online + SOTA Baseline' if online else 'Offline SOTA Baseline'}",
            f"- **Topic Focus**: {topic or 'Full Project Stack'}",
            f"- **Android Modules Scanned**: {len(stack['android_modules'])}",
            f"- **Python Packages Scanned**: {len(stack['python_deps'])}",
            f"- **Node Packages Scanned**: {len(stack['node_deps'])}",
            "",
            "## Findings & Upgrade Recommendations",
            "",
        ]
        if findings:
            lines.extend(["| Area | Severity | Current | Target Standard | Recommendation |", "| :--- | :--- | :--- | :--- | :--- |"])
            for f in findings:
                lines.append(f"| `{f['area']}` | {f['severity']} | `{f['current']}` | `{f['target']}` | {f['recommendation']} |")
        else:
            lines.append("- All scanned manifests meet current SOTA baseline checks.")
        report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    table = Table(title=f"UniForge Researcher ({root.name})", show_lines=True)
    table.add_column("Area", style="cyan")
    table.add_column("Severity", style="bold")
    table.add_column("Current")
    table.add_column("Target Standard", style="green")
    for f in findings:
        table.add_row(f["area"], f["severity"], f["current"], f["target"])
    if findings:
        console.print(table)
    else:
        console.print("[bold green]All scanned manifests meet current SOTA baseline checks.[/bold green]")

    return {
        "project_root": str(root),
        "stack": stack,
        "findings": findings,
        "report_path": str(report_path) if report_path else None,
    }
