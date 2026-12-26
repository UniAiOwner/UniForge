"""UniForge SpecArchitect: Principal Product & Systems Document Designer Persona.

Enforces zero-guesswork engineering specifications:
- Rejects shallow 1-page summaries and TBD/placeholder stubs.
- Requires concrete contracts (schemas, state machines, tokens, wireframes, or test inputs).
- Requires failure-mode / edge-case matrices and verifiable acceptance criteria.
"""

from __future__ import annotations

import ast
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Set

from uniforge.spec_architect_blueprints import (
    build_android_clean_graph,
    build_nextjs_graph,
    build_python_cli_graph,
    export_file_graph_markdown,
)
from uniforge.spec_architect_models import (
    FileGraphAuditReport,
    FileGraphBlueprint,
    FileNode,
    SpecAuditItem,
    SpecDirectoryReport,
    WiringVerificationReport,
)
from uniforge.spec_architect_templates import (
    render_kotlin_file,
    render_nextjs_file,
    render_python_cli_file,
)

logger = logging.getLogger(__name__)


PLACEHOLDER_RE = re.compile(r"\b(?:TODO|TBD|FIXME|coming soon|to be decided)\b", re.IGNORECASE)


class SpecArchitect:
    """Principal Engineering Doc Designer persona for UniForge."""

    ROLE_SUMMARY = (
        "Principal Product & Systems Spec Architect — produces zero-guesswork blueprints "
        "with exact schemas, MVI state contracts, edge-case matrices, and test criteria."
    )

    def audit_spec_file(
        self, path: Path, min_bytes: int = 4096, strict_sections: bool = False
    ) -> SpecAuditItem:
        p = Path(path)
        if not p.exists() or not p.is_file():
            return SpecAuditItem(
                file_path=str(p),
                size_bytes=0,
                word_count=0,
                has_concrete_artifacts=False,
                has_edge_cases=False,
                has_acceptance_criteria=False,
                has_placeholders=False,
                passed=False,
                gaps=[f"File not found: {p}"],
            )

        text = p.read_text(encoding="utf-8", errors="ignore")
        size_bytes = len(text.encode("utf-8"))
        words = len(text.split())

        has_code_or_table = ("```" in text) or ("|---" in text) or ("| :---" in text)
        has_edge_cases = bool(re.search(r"(?:edge\s*case|failure\s*mode|offline|error\s*state|rollback|lockout)", text, re.IGNORECASE))
        has_acceptance = bool(re.search(r"(?:acceptance|test|verify|sla|criteria|contract|assert)", text, re.IGNORECASE))
        has_placeholders = bool(PLACEHOLDER_RE.search(text))

        gaps: List[str] = []
        if size_bytes < min_bytes:
            gaps.append(f"Document too shallow ({size_bytes} bytes < {min_bytes} bytes minimum for Principal spec).")
        if not has_code_or_table:
            gaps.append("Missing concrete artifacts (no code/schema blocks, wireframes, or structured tables).")
        if not has_edge_cases:
            gaps.append("Missing explicit edge-case or failure-mode analysis.")
        if not has_acceptance:
            gaps.append("Missing verifiable acceptance criteria / test contracts.")
        if has_placeholders:
            gaps.append("Contains unresolved placeholder markers (TODO/TBD/FIXME).")

        missing_sections: List[str] = []
        if strict_sections:
            for req in ("Architecture", "Invariants", "Verification"):
                if not re.search(rf"^#+\s+.*{req}", text, re.IGNORECASE | re.MULTILINE):
                    missing_sections.append(req)
            if missing_sections:
                gaps.append(f"Missing required headings: {', '.join(missing_sections)}.")

        return SpecAuditItem(
            file_path=str(p),
            size_bytes=size_bytes,
            word_count=words,
            has_concrete_artifacts=has_code_or_table,
            has_edge_cases=has_edge_cases,
            has_acceptance_criteria=has_acceptance,
            has_placeholders=has_placeholders,
            passed=(len(gaps) == 0),
            gaps=gaps,
            missing_sections=missing_sections,
        )

    def audit_spec_dir(self, plan_dir: Path, min_bytes: int = 4096) -> SpecDirectoryReport:
        root = Path(plan_dir).resolve()
        if not root.exists() or not root.is_dir():
            return SpecDirectoryReport(
                plan_dir=str(root),
                total_docs=0,
                passed_docs=0,
                failed_docs=1,
                passed=False,
                items=[SpecAuditItem(
                    file_path=str(root),
                    size_bytes=0,
                    word_count=0,
                    has_concrete_artifacts=False,
                    has_edge_cases=False,
                    has_acceptance_criteria=False,
                    has_placeholders=False,
                    passed=False,
                    gaps=[f"Plan directory not found: {root}"],
                )],
            )

        md_files = sorted(
            f for f in root.rglob("*.md")
            if f.name.upper() not in ("00_MASTER_INDEX.MD", "MASTER_ARCHITECTURE_BLUEPRINT.MD")
        )
        items = [self.audit_spec_file(f, min_bytes=min_bytes) for f in md_files]
        passed_count = sum(1 for i in items if i.passed)
        failed_count = len(items) - passed_count
        return SpecDirectoryReport(
            plan_dir=str(root),
            total_docs=len(items),
            passed_docs=passed_count,
            failed_docs=failed_count,
            passed=(len(items) > 0 and failed_count == 0),
            items=items,
        )

    def build_domain_invariants(self, domain: str) -> List[str]:
        d = domain.lower()
        invariants = [
            "Zero-Guesswork Contracts: Define exact field types, nullability, and error states.",
            "Fail-Closed Boundaries: Every I/O, network, and user-input boundary must validate and recover cleanly.",
        ]
        if any(k in d for k in ("ledger", "fintech", "finance", "payment", "khata", "pos")):
            invariants.extend([
                "Law ACC-001 (64-bit Integer Paise): All monetary values stored/computed as Long/Int minor units; BigDecimal for string parsing; zero Double/Float.",
                "Append-Only Financial Integrity: Never silently overwrite ledger entries; use is_superseded + reversal records.",
            ])
        if any(k in d for k in ("android", "kotlin", "mobile")):
            invariants.extend([
                "Safe Room Migrations: exportSchema=true + explicit Migration(from, to); fallbackToDestructiveMigration strictly banned.",
                "Security: android:allowBackup=false; PBKDF2-600k/Argon2id PIN + Android Keystore biometrics.",
                "Ergonomics & Sunlight UI: >=48dp touch targets, >=4.5:1 text contrast, 60fps LazyColumn without heavy blur shaders.",
            ])
        return invariants

    def scaffold_step_blueprint(
        self,
        step_title: str,
        project_name: str,
        domain: str,
        vision: str,
    ) -> str:
        invariants = self.build_domain_invariants(domain)
        inv_md = "\n".join(f"- {inv}" for inv in invariants)
        return f"""# {step_title} — {project_name}

> **Persona:** UniForge `SpecArchitect` (Zero-Guesswork Engineering Blueprint)  
> **Domain:** `{domain}`  
> **Core Vision:** {vision}

---

## 1. Context, User Psychology & Design Intent
- Explain *why* this layer exists, what human friction it removes, and what happens if it is designed poorly.

---

## 2. Locked Domain Invariants
{inv_md}

---

## 3. Concrete Contracts, Schemas & Flows
```text
Define exact Kotlin/Python models, MVI UiState/UiIntent/UiEffect, Room DDL, or ASCII wireframes here.
```

| Dimension | Specification | Constraint / SLA |
|---|---|---|
| Primary Contract | Exact typed model / API | Strict validation |
| Latency / FPS | Target response budget | Measurable SLA |

---

## 4. Failure Modes & Edge-Case Matrix

| ID | Failure / Edge Scenario | Trigger | Deterministic Recovery Behavior |
|---|---|---|---|
| **EC-01** | Offline / Network Drop | Airplane mode or timeout | Persist locally; queue background retry |
| **EC-02** | Invalid / Boundary Input | Negative, overflow, or malformed input | Fail-closed validation with human message |
| **EC-03** | Mid-Operation Process Kill | OS kills process mid-write | Atomic DB transaction rollback; zero partial state |

---

## 5. Verifiable Acceptance Criteria & Test Contracts
1. **Unit Contract:** Exact function/usecase + exact input/output assertions.
2. **Integration / Migration Contract:** Real DB/API lifecycle verification.
3. **UniForge Gate:** Must pass `uniforge spec audit`, `uniwatch check`, and `uniforge repo audit`.
"""

    @staticmethod
    def _compute_build_waves(graph: FileGraphBlueprint) -> List[List[str]]:
        """Compute topological build waves for an acyclic FileGraphBlueprint."""
        build_waves: List[List[str]] = []
        remaining = {n.file_id: set(n.depends_on) for n in graph.nodes}
        built: Set[str] = set()
        while remaining:
            wave = sorted(fid for fid, deps in remaining.items() if deps.issubset(built))
            if not wave:
                break
            build_waves.append(wave)
            built.update(wave)
            for fid in wave:
                del remaining[fid]
        return build_waves

    def audit_file_graph(self, graph: FileGraphBlueprint) -> FileGraphAuditReport:
        node_map: Dict[str, FileNode] = {n.file_id: n for n in graph.nodes}
        dangling: List[str] = []
        layer_violations: List[str] = []
        cycles: List[str] = []
        forbidden_layer_deps = {"domain": {"data", "presentation", "di", "app"}, "data": {"presentation", "app"}, "presentation": {"data", "app"}}

        for node in graph.nodes:
            for dep_id in node.depends_on:
                if dep_id not in node_map:
                    dangling.append(f"{node.file_id} -> missing '{dep_id}'")
                elif node_map[dep_id].layer in forbidden_layer_deps.get(node.layer, set()):
                    layer_violations.append(f"Layer violation: {node.file_id} ({node.layer}) cannot depend on {dep_id} ({node_map[dep_id].layer})")

        state: Dict[str, int] = {}

        def _dfs(curr: str, stack: List[str]) -> None:
            state[curr] = 1
            for dep in node_map[curr].depends_on:
                if dep not in node_map:
                    continue
                st = state.get(dep, 0)
                if st == 1:
                    cycles.append(" -> ".join(stack[stack.index(dep):] + [dep]))
                elif st == 0:
                    _dfs(dep, stack + [dep])
            state[curr] = 2

        for fid in node_map:
            if state.get(fid, 0) == 0:
                _dfs(fid, [fid])

        referenced_ids = {dep for n in graph.nodes for dep in n.depends_on}
        orphan_files = [f"{n.file_id} ({n.path})" for n in graph.nodes if n.layer not in ("app", "test") and n.file_id not in referenced_ids]
        build_waves = self._compute_build_waves(graph) if (not cycles and not dangling) else []
        passed = not (dangling or layer_violations or cycles or orphan_files)
        return FileGraphAuditReport(
            project_name=graph.project_name, total_files=len(graph.nodes), passed=passed,
            cycles=cycles, layer_violations=layer_violations, dangling_deps=dangling,
            orphan_files=orphan_files, build_waves=build_waves,
        )

    def build_android_clean_graph(self, project_name: str) -> FileGraphBlueprint:
        return build_android_clean_graph(project_name)

    def export_file_graph_markdown(self, graph: FileGraphBlueprint, audit: FileGraphAuditReport) -> str:
        return export_file_graph_markdown(graph, audit)

    def build_python_cli_graph(self, project_name: str) -> FileGraphBlueprint:
        return build_python_cli_graph(project_name)

    def build_nextjs_graph(self, project_name: str) -> FileGraphBlueprint:
        return build_nextjs_graph(project_name)

    @staticmethod
    def _parse_python_ast_imports(text: str) -> Optional[tuple[List[str], Set[str]]]:
        """Parse Python AST imports and symbols; return None on SyntaxError."""
        try:
            tree = ast.parse(text)
        except SyntaxError as exc:
            logger.warning("Falling back to regex symbol extraction after Python SyntaxError: %s", exc)
            return None
        imports: List[str] = []
        symbols: Set[str] = set()
        for stmt in ast.walk(tree):
            if isinstance(stmt, ast.Import):
                imports.extend(alias.name for alias in stmt.names)
            elif isinstance(stmt, ast.ImportFrom) and stmt.module:
                imports.append(stmt.module)
            elif isinstance(stmt, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols.add(stmt.name)
        return imports, symbols

    @staticmethod
    def _extract_imports_and_symbols(text: str, ext: str) -> tuple[List[str], Set[str]]:
        """Extract imports and declared symbol names using Python AST or Kotlin/TS patterns."""
        if ext == ".py":
            parsed = SpecArchitect._parse_python_ast_imports(text)
            if parsed is not None:
                return parsed

        imports = [m.group(1).strip() for m in re.finditer(r"^\s*(?:import|from)\s+([A-Za-z0-9_.\/*{},\s'\"]+)", text, re.MULTILINE)]
        symbols = {m.group(1) for m in re.finditer(r"\b(?:class|interface|object|fun|function|const|type|enum)\s+([A-Za-z_][A-Za-z0-9_]*)", text)}
        return imports, symbols

    @staticmethod
    def _check_strict_node_wiring(
        node: FileNode, text: str, symbols: Set[str], node_by_id: Dict[str, FileNode]
    ) -> tuple[List[str], List[str]]:
        """Verify expected exports and entrypoint references for a FileNode."""
        missing_exports = [f"{node.path} missing expected export '{exp}'" for exp in node.exports if exp not in symbols]
        unwired: List[str] = []
        is_entrypoint = node.layer == "app" or Path(node.path).name in {"MainActivity.kt", "main.py", "layout.tsx", "App.kt"}
        if not (is_entrypoint and (node.depends_on or node.wired_to)):
            return missing_exports, unwired
        expected_refs = [node_by_id[ref] for ref in (node.depends_on + node.wired_to) if ref in node_by_id]
        referenced = any(Path(rn.path).stem in text or any(exp in text for exp in rn.exports) for rn in expected_refs)
        if expected_refs and not referenced:
            unwired.append(f"{node.path} entrypoint does not reference any planned dependency/navigation target")
        return missing_exports, unwired

    def verify_wiring(
        self, graph: FileGraphBlueprint, repo_root: Path, strict_ast: bool = False
    ) -> WiringVerificationReport:
        root = Path(repo_root).resolve()
        missing: List[str] = []
        existing_count = 0
        import_violations: List[str] = []
        unwired_entrypoints: List[str] = []
        missing_exports: List[str] = []
        node_by_id = {n.file_id: n for n in graph.nodes}

        for node in graph.nodes:
            target = root / node.path
            if not target.is_file():
                missing.append(node.path)
                continue
            existing_count += 1
            text = target.read_text(encoding="utf-8", errors="ignore")
            imports, symbols = self._extract_imports_and_symbols(text, target.suffix.lower())
            import_blob = "\n".join(imports) + "\n" + text

            if node.layer == "domain" and re.search(r"(?:\bfrom|\bimport)\s+[^\n]*(?:\.data\.|\.presentation\.|\.di\.|/data/|/presentation/|/di/)", import_blob):
                import_violations.append(f"{node.path} (domain) imports forbidden data/presentation/di layer")
            elif node.layer == "presentation" and re.search(r"(?:\bfrom|\bimport)\s+[^\n]*(?:\.data\.|/data/)", import_blob):
                import_violations.append(f"{node.path} (presentation) directly imports data layer")

            if strict_ast:
                m_exp, u_ent = self._check_strict_node_wiring(node, text, symbols, node_by_id)
                missing_exports.extend(m_exp)
                unwired_entrypoints.extend(u_ent)

        passed = not (missing or import_violations or unwired_entrypoints or missing_exports)
        return WiringVerificationReport(
            project_name=graph.project_name, repo_root=str(root), total_planned=len(graph.nodes),
            existing_count=existing_count, missing_files=missing, layer_import_violations=import_violations,
            unwired_entrypoints=unwired_entrypoints, missing_exports=missing_exports, passed=passed,
        )

    @staticmethod
    def _render_python_cli_file(
        node: FileNode,
        slug: str,
        project_name: str,
    ) -> str:
        """Render runnable, Law-000-compliant starter modules for python_cli blueprints."""
        return render_python_cli_file(node, slug=slug, project_name=project_name)

    @staticmethod
    def _render_nextjs_file(node: FileNode, project_name: str) -> str:
        """Render runnable starter TypeScript/Next.js modules matching FileGraphBlueprint."""
        return render_nextjs_file(node, project_name)

    @staticmethod
    def _render_kotlin_file(node: FileNode, pkg_line: str) -> str:
        """Render clean Kotlin structural starter respecting Zero-@Suppress and Long paise."""
        return render_kotlin_file(node, pkg_line)

    def scaffold_graph_stubs(
        self,
        graph: FileGraphBlueprint,
        repo_root: Path,
        force: bool = False,
        runnable: bool = False,
    ) -> List[str]:
        root = Path(repo_root).resolve()
        created: List[str] = []
        slug = re.sub(r"[^a-z0-9_]+", "_", graph.project_name.lower()).strip("_") or "app"
        is_runnable_py = runnable and graph.stack == "python_cli"
        if is_runnable_py:
            init_file = root / "src" / slug / "__init__.py"
            if force or not init_file.exists():
                init_file.parent.mkdir(parents=True, exist_ok=True)
                init_file.write_text(f'"""{graph.project_name} package."""\n', encoding="utf-8")
                created.append(f"src/{slug}/__init__.py")
            pyproject_file = root / "pyproject.toml"
            if force or not pyproject_file.exists():
                pyproject_file.write_text(
                    f'[project]\nname = "{slug}"\nversion = "0.1.0"\nrequires-python = ">=3.11"\n'
                    'dependencies = ["pydantic>=2.0", "typer>=0.9"]\n\n'
                    '[tool.pytest.ini_options]\npythonpath = ["src"]\n',
                    encoding="utf-8",
                )
                created.append("pyproject.toml")

        for node in graph.nodes:
            target = root / node.path
            if target.exists() and not force:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if node.path.endswith(".kt"):
                # Derive package from java/<pkg>/...
                parts = node.path.replace("\\", "/").split("/java/")
                pkg_line = ""
                if len(parts) == 2:
                    pkg_dir = parts[1].rsplit("/", 1)[0].replace("/", ".")
                    pkg_line = f"package {pkg_dir}\n\n"
                content = (
                    self._render_kotlin_file(node, pkg_line)
                    if runnable
                    else f"{pkg_line}// Responsibility: {node.responsibility}\n// Layer: {node.layer}\n"
                )
            elif node.path.endswith(".py") and is_runnable_py:
                content = self._render_python_cli_file(node, slug=slug, project_name=graph.project_name)
            elif node.path.endswith(".py"):
                content = f'"""{node.responsibility} (Layer: {node.layer})."""\n'
            elif runnable and graph.stack == "nextjs_postgres" and node.path.endswith((".ts", ".tsx")):
                content = self._render_nextjs_file(node, graph.project_name)
            else:
                content = f"// {node.responsibility} (Layer: {node.layer})\n"
            target.write_text(content, encoding="utf-8")
            created.append(node.path)
        return created


__all__ = [
    "FileGraphAuditReport",
    "FileGraphBlueprint",
    "FileNode",
    "PLACEHOLDER_RE",
    "SpecArchitect",
    "SpecAuditItem",
    "SpecDirectoryReport",
    "WiringVerificationReport",
]
