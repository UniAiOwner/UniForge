"""UniForge Deep Self-Awareness & Rattle-Grade Upgrade Suggestion Engine.

Introspects UniForge's own modules (`src/` and `packages/*/src/`) and tests (`tests/`,
`packages/*/tests/`) using AST anatomy, Tarjan's Strongly Connected Components (SCC)
cycle detection, transitive blast-radius cardinality, SHA-256 delta tracking against
`.unigov/self_awareness.json`, and Anti-Rogue kernel immutability classification.
"""

from __future__ import annotations

import json
import re
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from uniforge.repo_anatomy import dissect_file_anatomy

_EXCLUDED_PARTS = frozenset({
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "_uncommitted_wip",
    ".unigov",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
})


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ModuleProfile(BaseModel):
    module_name: str
    rel_path: str
    package: str
    sha256: str
    lines: int
    classes: List[str] = Field(default_factory=list)
    functions: List[str] = Field(default_factory=list)
    internal_imports: List[str] = Field(default_factory=list)
    direct_dependents: List[str] = Field(default_factory=list)
    transitive_blast_radius: int = 0
    matching_tests: List[str] = Field(default_factory=list)
    has_tests: bool = False
    is_immutable_kernel: bool = False


class SelfAwarenessDelta(BaseModel):
    added: List[str] = Field(default_factory=list)
    modified: List[str] = Field(default_factory=list)
    removed: List[str] = Field(default_factory=list)
    unchanged_count: int = 0


class SelfAwarenessSnapshot(BaseModel):
    repo_root: str
    generated_at: str = Field(default_factory=_now_utc_iso)
    total_modules: int
    total_test_files: int
    total_lines: int
    untested_high_blast_count: int = 0
    dependency_cycles: List[List[str]] = Field(default_factory=list)
    delta: SelfAwarenessDelta = Field(default_factory=SelfAwarenessDelta)
    modules: List[ModuleProfile] = Field(default_factory=list)


class UpgradeSuggestion(BaseModel):
    suggestion_id: str
    priority: str  # CRITICAL, HIGH, MEDIUM, LOW
    category: str  # CYCLIC_DEPENDENCY, INVARIANT_STRENGTHENING, CODE_COMPACTNESS, DEAD_CODE, TOKEN_ECONOMY
    target_module: str
    target_path: str
    rationale: str
    evidence: Dict[str, Any] = Field(default_factory=dict)
    is_immutable_kernel: bool = False
    action_hint: str = ""


def _is_excluded(rel_parts: Tuple[str, ...]) -> bool:
    return any(part in _EXCLUDED_PARTS for part in rel_parts)


def _derive_module_identity(rel_posix: str) -> Tuple[str, str]:
    """Return (dotted_module_name, package_name) from relative POSIX path."""
    parts = rel_posix.split("/")
    if parts[0] == "src" and len(parts) >= 2:
        mod_parts = parts[1:]
        pkg = mod_parts[0]
    elif parts[0] == "packages" and "src" in parts:
        src_idx = parts.index("src")
        pkg = parts[1] if len(parts) > 1 else "packages"
        mod_parts = parts[src_idx + 1 :]
    else:
        pkg = parts[0]
        mod_parts = parts
    stem = mod_parts[-1][:-3] if mod_parts[-1].endswith(".py") else mod_parts[-1]
    if stem == "__init__":
        dotted = ".".join(mod_parts[:-1]) or pkg
    else:
        dotted = ".".join([*mod_parts[:-1], stem])
    return dotted, pkg


def _collect_python_sources_and_tests(repo_root: Path) -> Tuple[List[Path], List[Path]]:
    """Collect real source modules under src/ & packages/*/src/ and test files under tests/."""
    src_roots: List[Path] = []
    test_roots: List[Path] = []

    if (repo_root / "src").is_dir():
        src_roots.append(repo_root / "src")
    if (repo_root / "tests").is_dir():
        test_roots.append(repo_root / "tests")
    pkg_dir = repo_root / "packages"
    if pkg_dir.is_dir():
        for pkg in sorted(pkg_dir.iterdir()):
            if not pkg.is_dir() or pkg.name in _EXCLUDED_PARTS:
                continue
            if (pkg / "src").is_dir():
                src_roots.append(pkg / "src")
            if (pkg / "tests").is_dir():
                test_roots.append(pkg / "tests")

    src_files: List[Path] = []
    for root in src_roots:
        for p in sorted(root.rglob("*.py")):
            if not _is_excluded(p.relative_to(repo_root).parts):
                src_files.append(p)

    test_files: List[Path] = []
    for root in test_roots:
        for p in sorted(root.rglob("*.py")):
            if not _is_excluded(p.relative_to(repo_root).parts):
                test_files.append(p)

    return src_files, test_files


def tarjan_scc_cycles(adj: Dict[str, List[str]]) -> List[List[str]]:
    """Find all non-trivial Strongly Connected Components (cycles) in O(V + E)."""
    index = 0
    indices: Dict[str, int] = {}
    lowlink: Dict[str, int] = {}
    stack: List[str] = []
    on_stack: Set[str] = set()
    cycles: List[List[str]] = []

    # Iterative Tarjan avoids Python recursion limit on large graphs.
    for start in sorted(adj):
        if start in indices:
            continue
        call_stack: List[Tuple[str, int]] = [(start, 0)]
        indices[start] = lowlink[start] = index
        index += 1
        stack.append(start)
        on_stack.add(start)

        while call_stack:
            v, ni = call_stack[-1]
            neighbors = adj.get(v, [])
            if ni < len(neighbors):
                call_stack[-1] = (v, ni + 1)
                w = neighbors[ni]
                if w not in indices:
                    indices[w] = lowlink[w] = index
                    index += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, 0))
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], indices[w])
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    lowlink[parent] = min(lowlink[parent], lowlink[v])
                if lowlink[v] == indices[v]:
                    scc: List[str] = []
                    while True:
                        w = stack.pop()
                        on_stack.discard(w)
                        scc.append(w)
                        if w == v:
                            break
                    if len(scc) > 1 or v in adj.get(v, []):
                        cycles.append(sorted(scc))

    return sorted(cycles)


def _transitive_reachable_count(node: str, reverse_adj: Dict[str, List[str]]) -> int:
    """BFS transitive blast radius |Reachable_in(node)|."""
    seen: Set[str] = {node}
    q: deque[str] = deque([node])
    while q:
        cur = q.popleft()
        for nxt in reverse_adj.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return len(seen) - 1


def _is_kernel_protected(rel_path: str, repo_root: Path) -> bool:
    try:
        from unigov.evolution import AntiRogueSentinel

        locked, _ = AntiRogueSentinel.is_path_immutable(rel_path, repo_root)
        return bool(locked)
    except ImportError:
        return any(
            pat in rel_path
            for pat in ("tests/", "evolution.py", "z3_prover.py", "gatekeeper.py", "doctor.py")
        )


def inspect_self_architecture(
    repo_root: Path,
    *,
    persist: bool = True,
) -> SelfAwarenessSnapshot:
    """Build a live, delta-aware AST + Tarjan-SCC + blast-radius self-model."""
    root = Path(repo_root).resolve()
    src_files, test_files = _collect_python_sources_and_tests(root)

    raw_modules: Dict[str, Dict[str, Any]] = {}
    for sf in src_files:
        info = dissect_file_anatomy(sf, root)
        dotted, pkg = _derive_module_identity(info["path"])
        raw_modules[dotted] = {**info, "rel_path": info["path"], "module_name": dotted, "package": pkg}

    known_names = set(raw_modules.keys())
    adj: Dict[str, List[str]] = {m: [] for m in known_names}
    reverse_adj: Dict[str, List[str]] = {m: [] for m in known_names}

    for mod_name, info in raw_modules.items():
        deps: Set[str] = set()
        pkg_prefix = mod_name.rsplit(".", 1)[0] if "." in mod_name else ""
        is_init = info["rel_path"].endswith("/__init__.py")
        for imp in info.get("imports", []):
            candidates = [imp]
            if is_init and "." not in imp:
                candidates.append(f"{mod_name}.{imp}")
            if pkg_prefix and "." not in imp:
                candidates.append(f"{pkg_prefix}.{imp}")
            if "." in imp:
                candidates.append(imp.rsplit(".", 1)[0])
            for cand in candidates:
                if cand in known_names and cand != mod_name:
                    deps.add(cand)
                    break
        adj[mod_name] = sorted(deps)
        for dep in deps:
            reverse_adj[dep].append(mod_name)

    for dep in reverse_adj:
        reverse_adj[dep].sort()

    cycles = tarjan_scc_cycles(adj)

    # Index test file imports & stems for fast matching without quadratic loops.
    test_index: List[Tuple[str, Set[str], str]] = []
    for tf in test_files:
        t_info = dissect_file_anatomy(tf, root)
        t_rel = t_info["path"]
        t_imps = set(t_info.get("imports", []))
        t_stem = tf.stem.lower()
        test_index.append((t_rel, t_imps, t_stem))

    profiles: List[ModuleProfile] = []
    untested_high_blast = 0
    for mod_name in sorted(known_names):
        info = raw_modules[mod_name]
        leaf = mod_name.rsplit(".", 1)[-1].lower()
        matches: List[str] = []
        for t_rel, t_imps, t_stem in test_index:
            if mod_name in t_imps or any(imp.startswith(f"{mod_name}.") for imp in t_imps):
                matches.append(t_rel)
            elif leaf not in {"__init__", "cli", "models", "utils", "types"} and re.search(
                rf"(^|_){re.escape(leaf)}($|_)", t_stem
            ):
                matches.append(t_rel)

        blast = _transitive_reachable_count(mod_name, reverse_adj)
        has_tests = len(matches) > 0
        if not has_tests and blast >= 3:
            untested_high_blast += 1

        profiles.append(
            ModuleProfile(
                module_name=mod_name,
                rel_path=info["rel_path"],
                package=info["package"],
                sha256=info["sha256"],
                lines=int(info["lines"]),
                classes=[c["name"] if isinstance(c, dict) else str(c) for c in info.get("classes", [])],
                functions=[f["name"] if isinstance(f, dict) else str(f) for f in info.get("functions", [])],
                internal_imports=adj[mod_name],
                direct_dependents=reverse_adj[mod_name],
                transitive_blast_radius=blast,
                matching_tests=sorted(set(matches)),
                has_tests=has_tests,
                is_immutable_kernel=_is_kernel_protected(info["rel_path"], root),
            )
        )

    state_file = root / ".unigov" / "self_awareness.json"
    prev_hashes: Dict[str, str] = {}
    if state_file.is_file():
        try:
            prev_data = json.loads(state_file.read_text(encoding="utf-8"))
            for prev_mod in prev_data.get("modules", []):
                if isinstance(prev_mod, dict) and "module_name" in prev_mod and "sha256" in prev_mod:
                    prev_hashes[str(prev_mod["module_name"])] = str(prev_mod["sha256"])
        except (OSError, json.JSONDecodeError):
            prev_hashes = {}

    cur_hashes = {m.module_name: m.sha256 for m in profiles}
    added = sorted(m for m in cur_hashes if m not in prev_hashes)
    removed = sorted(m for m in prev_hashes if m not in cur_hashes)
    modified = sorted(m for m in cur_hashes if m in prev_hashes and cur_hashes[m] != prev_hashes[m])
    unchanged = sum(1 for m in cur_hashes if m in prev_hashes and cur_hashes[m] == prev_hashes[m])

    snapshot = SelfAwarenessSnapshot(
        repo_root=str(root),
        total_modules=len(profiles),
        total_test_files=len(test_files),
        total_lines=sum(m.lines for m in profiles),
        untested_high_blast_count=untested_high_blast,
        dependency_cycles=cycles,
        delta=SelfAwarenessDelta(
            added=added,
            modified=modified,
            removed=removed,
            unchanged_count=unchanged,
        ),
        modules=profiles,
    )

    if persist:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(snapshot.model_dump_json(indent=2), encoding="utf-8")

    return snapshot


def generate_upgrade_suggestions(
    repo_root: Path,
    snapshot: Optional[SelfAwarenessSnapshot] = None,
) -> List[UpgradeSuggestion]:
    """Synthesize ranked, evidence-backed self-upgrade suggestions from self-awareness + learner."""
    root = Path(repo_root).resolve()
    snap = snapshot or inspect_self_architecture(root, persist=True)
    suggestions: List[UpgradeSuggestion] = []
    idx = 1

    # 1. Tarjan SCC Dependency Cycles (CRITICAL)
    for cycle in snap.dependency_cycles:
        first_mod = next((m for m in snap.modules if m.module_name == cycle[0]), None)
        suggestions.append(
            UpgradeSuggestion(
                suggestion_id=f"SUG-{idx:03d}",
                priority="CRITICAL",
                category="CYCLIC_DEPENDENCY",
                target_module=" <-> ".join(cycle),
                target_path=first_mod.rel_path if first_mod else cycle[0],
                rationale="Tarjan SCC detected an internal circular import cycle.",
                evidence={"cycle_members": cycle, "cycle_length": len(cycle)},
                is_immutable_kernel=bool(first_mod and first_mod.is_immutable_kernel),
                action_hint="Extract shared contracts/models into a leaf module to restore strict DAG.",
            )
        )
        idx += 1

    # 2. High Blast-Radius Untested Modules (HIGH)
    for mod in sorted(snap.modules, key=lambda m: (-m.transitive_blast_radius, -m.lines)):
        if mod.module_name.endswith(".__init__") or mod.has_tests:
            continue
        if mod.transitive_blast_radius >= 3:
            suggestions.append(
                UpgradeSuggestion(
                    suggestion_id=f"SUG-{idx:03d}",
                    priority="HIGH",
                    category="INVARIANT_STRENGTHENING",
                    target_module=mod.module_name,
                    target_path=mod.rel_path,
                    rationale=(
                        f"Transitive blast radius is {mod.transitive_blast_radius} modules "
                        "with zero direct test coverage."
                    ),
                    evidence={
                        "transitive_blast_radius": mod.transitive_blast_radius,
                        "direct_dependents": len(mod.direct_dependents),
                        "lines": mod.lines,
                    },
                    is_immutable_kernel=mod.is_immutable_kernel,
                    action_hint=f"Add targeted unit tests importing `{mod.module_name}`.",
                )
            )
            idx += 1

    # 3. Overgrown Modules > 550 LOC (MEDIUM)
    for mod in sorted(snap.modules, key=lambda m: -m.lines):
        if mod.lines > 550:
            suggestions.append(
                UpgradeSuggestion(
                    suggestion_id=f"SUG-{idx:03d}",
                    priority="MEDIUM",
                    category="CODE_COMPACTNESS",
                    target_module=mod.module_name,
                    target_path=mod.rel_path,
                    rationale=f"Module has {mod.lines} LOC ({len(mod.classes)} classes, {len(mod.functions)} functions).",
                    evidence={
                        "lines": mod.lines,
                        "classes": len(mod.classes),
                        "functions": len(mod.functions),
                    },
                    is_immutable_kernel=mod.is_immutable_kernel,
                    action_hint="Split cohesive helpers/subcommands into smaller single-purpose submodules.",
                )
            )
            idx += 1

    # 4. Leaf Unreferenced & Untested Modules (LOW)
    for mod in snap.modules:
        leaf = mod.module_name.rsplit(".", 1)[-1]
        if leaf in {"__init__", "cli", "__main__"}:
            continue
        if not mod.direct_dependents and not mod.has_tests and mod.lines > 0:
            suggestions.append(
                UpgradeSuggestion(
                    suggestion_id=f"SUG-{idx:03d}",
                    priority="LOW",
                    category="DEAD_CODE",
                    target_module=mod.module_name,
                    target_path=mod.rel_path,
                    rationale="No internal dependents and no matching unit test imports found.",
                    evidence={"lines": mod.lines, "direct_dependents": 0, "has_tests": False},
                    is_immutable_kernel=mod.is_immutable_kernel,
                    action_hint="Verify whether module is a standalone entrypoint, wire it, or retire if dead.",
                )
            )
            idx += 1

    # 5. Skill & Learning Hygiene Digest (TOKEN_ECONOMY)
    try:
        from uniskill.learner import capture_post_task_proposals

        digest = capture_post_task_proposals(root, skill_id="uniforge")
        hygiene = digest.get("hygiene_summary", {})
        dups = int(hygiene.get("duplicate_pairs", 0))
        conflicts = int(hygiene.get("conflict_pairs", 0))
        stale = int(hygiene.get("stale_skills", 0))
        if dups or conflicts or stale:
            suggestions.append(
                UpgradeSuggestion(
                    suggestion_id=f"SUG-{idx:03d}",
                    priority="MEDIUM" if conflicts else "LOW",
                    category="TOKEN_ECONOMY",
                    target_module="uniskill.registry",
                    target_path="packages/uniskill/src/uniskill/learner.py",
                    rationale=(
                        f"Skill hygiene detected duplicate_pairs={dups}, "
                        f"conflict_pairs={conflicts}, stale_skills={stale}."
                    ),
                    evidence=hygiene,
                    is_immutable_kernel=False,
                    action_hint="Run `uniskill audit` / consolidate duplicate skills to save context tokens.",
                )
            )
    except (ImportError, OSError, RuntimeError):
        pass

    priority_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    suggestions.sort(key=lambda s: (priority_rank.get(s.priority, 9), s.suggestion_id))
    return suggestions
