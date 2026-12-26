"""UniGov Safe Dead Code & Orphan AST Analyzer.

Scans multi-language codebases (Kotlin, Java, Python, TypeScript, JavaScript)
to identify unreferenced classes, orphan ViewModels, unused Composables,
and dead functions with zero callers, producing deterministic audit reports.
"""

import ast
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

logger = logging.getLogger(__name__)

console = Console()

# Excluded directory names (framework, build caches, git, etc.)
IGNORED_DIRS = {
    ".git", ".gradle", "build", "dist", "node_modules", ".idea",
    "__pycache__", ".pytest_cache", ".venv", "venv", ".unigov",
    "backups", "backups_live_cloud", "backups_live_device",
    "backups_live_pixel7a_now", "backups_live_realme_now", "extracted_zips",
}

# Framework entrypoint patterns and decorators that are implicitly called
ENTRYPOINT_ANNOTATIONS = {
    "AndroidEntryPoint", "HiltAndroidApp", "Composable", "Preview",
    "Test", "Before", "After", "BeforeEach", "AfterEach", "Inject",
    "Provides", "Singleton", "Dao", "Entity", "Database", "Query",
    "Insert", "Update", "Delete", "Transaction", "Override", "get", "post"
}

# Common Android and framework base types
FRAMEWORK_BASE_CLASSES = {
    "ComponentActivity", "Activity", "Application", "Service",
    "BroadcastReceiver", "Worker", "CoroutineWorker", "Fragment"
}


@dataclass
class DeadSymbol:
    file_path: Path
    symbol_name: str
    symbol_type: str  # Class, Composable, ViewModel, Repository, Function, Interface
    start_line: int
    line_count: int
    confidence: str   # HIGH, MEDIUM
    reason: str
    test_only: bool = False


@dataclass
class DeadCodeReport:
    project_root: Path
    total_files_scanned: int
    dead_symbols: List[DeadSymbol] = field(default_factory=list)
    dead_files: List[Path] = field(default_factory=list)
    total_dead_lines: int = 0
    scanned_languages: Set[str] = field(default_factory=set)


class DeadCodeScanner:
    """Scans codebase ASTs and constructs cross-file identifier usage indices."""

    def __init__(self, project_root: Path):
        self.root = project_root.resolve()
        self.declared_symbols: Dict[str, List[Tuple[Path, str, int, int]]] = {}  # name -> [(path, type, line, count)]
        self.file_declarations: Dict[Path, List[str]] = {}
        self.identifier_usage: Dict[str, Set[Path]] = {}
        self.all_files: List[Path] = []

    def scan(self, target_dir: Optional[Path] = None) -> DeadCodeReport:
        scan_dir = (target_dir or self.root).resolve()
        self._collect_source_files(scan_dir)
        self._extract_declarations()
        self._build_usage_index()
        return self._detect_dead_symbols()

    def _collect_source_files(self, scan_dir: Path):
        self.all_files = []
        extensions = {".kt", ".java", ".py", ".ts", ".tsx", ".js", ".jsx"}
        for root, dirs, files in os.walk(scan_dir):
            dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
            for file in files:
                p = Path(root) / file
                if p.suffix.lower() in extensions:
                    self.all_files.append(p)

    def _extract_declarations(self):
        for path in self.all_files:
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            symbols = []
            ext = path.suffix.lower()
            if ext in {".kt", ".java"}:
                symbols = self._extract_jvm_declarations(content, path)
            elif ext == ".py":
                symbols = self._extract_python_declarations(content, path)
            elif ext in {".ts", ".tsx", ".js", ".jsx"}:
                symbols = self._extract_js_ts_declarations(content, path)

            self.file_declarations[path] = [s[0] for s in symbols]
            for name, sym_type, line, count in symbols:
                if name not in self.declared_symbols:
                    self.declared_symbols[name] = []
                self.declared_symbols[name].append((path, sym_type, line, count))

    def _extract_jvm_declarations(self, content: str, path: Path) -> List[Tuple[str, str, int, int]]:
        symbols = []
        lines = content.splitlines()

        # Regular expressions for Kotlin / Java
        class_regex = re.compile(r'^\s*(?:@\w+\s+)*(?:public\s+|private\s+|internal\s+|abstract\s+|sealed\s+|open\s+|data\s+)*class\s+([A-Za-z0-9_]+)', re.MULTILINE)
        interface_regex = re.compile(r'^\s*(?:@\w+\s+)*(?:public\s+|private\s+|internal\s+|sealed\s+)*interface\s+([A-Za-z0-9_]+)', re.MULTILINE)
        object_regex = re.compile(r'^\s*(?:@\w+\s+)*(?:public\s+|private\s+|internal\s+)*object\s+([A-Za-z0-9_]+)', re.MULTILINE)
        composable_regex = re.compile(r'@Composable\s+(?:@\w+\s+)*(?:inline\s+)?fun\s+(?:[A-Za-z0-9_<>]+(?:\.[A-Za-z0-9_<>]+)?\.)?([A-Za-z0-9_]+)', re.MULTILINE)
        fun_regex = re.compile(r'^\s*(?:public\s+|private\s+|internal\s+|protected\s+)?fun\s+(?:[A-Za-z0-9_<>]+(?:\.[A-Za-z0-9_<>]+)?\.)?([A-Za-z0-9_]+)', re.MULTILINE)

        for i, line in enumerate(lines, 1):
            # Class match
            m = class_regex.match(line)
            if m:
                name = m.group(1)
                sym_type = "ViewModel" if "ViewModel" in name else ("Repository" if "Repository" in name else "Class")
                symbols.append((name, sym_type, i, len(lines)))
                continue

            # Interface match
            m = interface_regex.match(line)
            if m:
                symbols.append((m.group(1), "Interface", i, len(lines)))
                continue

            # Object match
            m = object_regex.match(line)
            if m:
                symbols.append((m.group(1), "Object", i, len(lines)))
                continue

            # Composable fun match
            m = composable_regex.search(line)
            if m:
                symbols.append((m.group(1), "Composable", i, 20))
                continue

            # Fun match
            m = fun_regex.match(line)
            if m and not line.strip().startswith("override"):
                name = m.group(1)
                if not name.startswith("get") and not name.startswith("set") and name not in {"main", "init"}:
                    symbols.append((name, "Function", i, 15))

        return symbols

    def _has_python_entrypoint_decorator(self, node: ast.AST) -> bool:
        py_entry_decorators = {"command", "callback", "fixture", "route", "get", "post", "put", "delete", "patch", "hook"}
        for dec in getattr(node, "decorator_list", []):
            target = dec.func if isinstance(dec, ast.Call) else dec
            name = getattr(target, "attr", None) or getattr(target, "id", "")
            if name in py_entry_decorators:
                return True
        return False

    def _extract_python_declarations(self, content: str, path: Path) -> List[Tuple[str, str, int, int]]:
        symbols = []
        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    sym_type = "Class"
                    line_count = (getattr(node, 'end_lineno', node.lineno) - node.lineno + 1)
                    symbols.append((node.name, sym_type, node.lineno, line_count))
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if node.name.startswith("__") or node.name.startswith("test_") or self._has_python_entrypoint_decorator(node):
                        continue
                    line_count = (getattr(node, 'end_lineno', node.lineno) - node.lineno + 1)
                    symbols.append((node.name, "Function", node.lineno, line_count))
        except SyntaxError as exc:
            logger.debug("Skipping Python dead-code AST parse for %s: %s", path, exc)
        return symbols

    def _extract_js_ts_declarations(self, content: str, path: Path) -> List[Tuple[str, str, int, int]]:
        symbols = []
        class_regex = re.compile(r'^\s*(?:export\s+)?(?:default\s+)?class\s+([A-Za-z0-9_]+)', re.MULTILINE)
        fun_regex = re.compile(r'^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z0-9_]+)', re.MULTILINE)
        const_fun_regex = re.compile(r'^\s*(?:export\s+)?const\s+([A-Za-z0-9_]+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>', re.MULTILINE)

        lines = content.splitlines()
        for i, line in enumerate(lines, 1):
            m = class_regex.match(line)
            if m:
                symbols.append((m.group(1), "Class", i, len(lines)))
                continue
            m = fun_regex.match(line)
            if m:
                name = m.group(1)
                sym_type = "Component" if name and name[0].isupper() else "Function"
                symbols.append((name, sym_type, i, 20))
                continue
            m = const_fun_regex.match(line)
            if m:
                name = m.group(1)
                sym_type = "Component" if name and name[0].isupper() else "Function"
                symbols.append((name, sym_type, i, 20))
        return symbols

    _TOKEN_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")

    def _build_usage_index(self):
        # Single-pass tokenization per file: O(files * tokens) instead of O(files * symbols)
        self._same_file_counts: Dict[Tuple[Path, str], int] = {}
        declared_keys = set(self.declared_symbols.keys())
        for path in self.all_files:
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            counts: Dict[str, int] = {}
            for tok in self._TOKEN_RE.findall(content):
                if tok in declared_keys:
                    counts[tok] = counts.get(tok, 0) + 1
                    self.identifier_usage.setdefault(tok, set()).add(path)
            for tok, cnt in counts.items():
                if cnt >= 2:
                    self._same_file_counts[(path, tok)] = cnt

    def _detect_dead_symbols(self) -> DeadCodeReport:
        report = DeadCodeReport(project_root=self.root, total_files_scanned=len(self.all_files))
        dead_symbols = []
        dead_files_map: Dict[Path, int] = {}

        def _is_test_path(p: Path) -> bool:
            try:
                rel = str(p.relative_to(self.root)).lower().replace("\\", "/")
            except ValueError:
                rel = str(p).lower().replace("\\", "/")
            fname = p.name.lower()
            return (
                fname.startswith("test_")
                or fname.endswith("_test.py")
                or fname.endswith("test.kt")
                or fname.endswith("test.java")
                or fname.endswith("spec.ts")
                or fname.endswith("test.ts")
                or "/test/" in rel
                or "/tests/" in rel
                or rel.startswith("tests/")
                or "/androidtest/" in rel
            )

        for name, decl_list in self.declared_symbols.items():
            for path, sym_type, line, line_count in decl_list:
                # Filter out framework entrypoints, tests & activities
                if name in {"MainActivity", "App", "Index", "Application", "Main", "run", "setup"}:
                    continue
                if name.endswith("Preview") or name.startswith("Preview"):
                    continue
                if _is_test_path(path) or name.startswith("test_"):
                    continue

                callers = self.identifier_usage.get(name, set())
                # Exclude the file where it is declared
                external_callers = {c for c in callers if c != path}

                # For private/internal helpers or same-file symbols, check >=2 occurrences in same file
                if len(external_callers) == 0:
                    if getattr(self, "_same_file_counts", {}).get((path, name), 0) >= 2:
                        continue

                test_callers = {c for c in external_callers if _is_test_path(c)}
                is_test_only = (len(external_callers) > 0 and len(external_callers) == len(test_callers))

                if len(external_callers) == 0:
                    dead_symbols.append(
                        DeadSymbol(
                            file_path=path,
                            symbol_name=name,
                            symbol_type=sym_type,
                            start_line=line,
                            line_count=line_count,
                            confidence="HIGH",
                            reason=f"Zero callers found across {len(self.all_files)} project files",
                            test_only=False,
                        )
                    )
                    dead_files_map[path] = dead_files_map.get(path, 0) + 1
                elif is_test_only:
                    dead_symbols.append(
                        DeadSymbol(
                            file_path=path,
                            symbol_name=name,
                            symbol_type=sym_type,
                            start_line=line,
                            line_count=line_count,
                            confidence="MEDIUM",
                            reason=f"Referenced ONLY by test files ({len(test_callers)} tests)",
                            test_only=True,
                        )
                    )

        # Check for completely orphan files (all declared symbols have 0 external callers)
        dead_files = []
        for path, count in dead_files_map.items():
            total_symbols = len(self.file_declarations.get(path, []))
            if total_symbols > 0 and count >= total_symbols:
                # Ensure the filename itself is not referenced anywhere
                stem = path.stem
                stem_callers = {c for c in self.identifier_usage.get(stem, set()) if c != path}
                if len(stem_callers) == 0:
                    dead_files.append(path)

        report.dead_symbols = sorted(dead_symbols, key=lambda s: (s.confidence != "HIGH", str(s.file_path), s.start_line))
        report.dead_files = dead_files
        report.total_dead_lines = sum(s.line_count for s in dead_symbols if s.confidence == "HIGH")
        report.scanned_languages = {p.suffix for p in self.all_files}
        return report


def render_dead_code_report(report: DeadCodeReport, show_medium: bool = False):
    """Renders the DeadCodeReport in a beautiful, non-destructive Rich table."""
    high_symbols = [s for s in report.dead_symbols if s.confidence == "HIGH"]
    med_symbols = [s for s in report.dead_symbols if s.confidence == "MEDIUM"]

    table = Table(
        title="⬢ UniGov Safe Dead Code & Orphan AST Audit Report",
        show_header=True,
        header_style="bold magenta",
        title_style="bold cyan",
    )
    table.add_column("Confidence", width=12, justify="center")
    table.add_column("Type", width=14, style="yellow")
    table.add_column("Symbol Name", width=32, style="bold white")
    table.add_column("File Path (Relative)", width=48, style="cyan")
    table.add_column("Line", width=6, justify="right")
    table.add_column("Est. Lines", width=10, justify="right")

    for s in high_symbols:
        rel_path = s.file_path.relative_to(report.project_root) if s.file_path.is_relative_to(report.project_root) else s.file_path
        table.add_row(
            "[bold red]HIGH (0 Callers)[/bold red]",
            s.symbol_type,
            s.symbol_name,
            str(rel_path),
            str(s.start_line),
            str(s.line_count),
        )

    if show_medium:
        for s in med_symbols:
            rel_path = s.file_path.relative_to(report.project_root) if s.file_path.is_relative_to(report.project_root) else s.file_path
            table.add_row(
                "[yellow]MEDIUM (Test Only)[/yellow]",
                s.symbol_type,
                s.symbol_name,
                str(rel_path),
                str(s.start_line),
                str(s.line_count),
            )

    console.print(table)

    summary_panel = (
        f"[bold white]Project Root:[/bold white] {report.project_root}\n"
        f"[bold white]Total Source Files Scanned:[/bold white] {report.total_files_scanned} files\n"
        f"[bold red]High-Confidence Dead Symbols (0 Callers):[/bold red] {len(high_symbols)}\n"
        f"[bold yellow]Medium-Confidence (Referenced only in tests):[/bold yellow] {len(med_symbols)}\n"
        f"[bold cyan]Completely Orphan Files (Zero references):[/bold cyan] {len(report.dead_files)}\n"
        f"[bold green]Estimated Lines Recoverable:[/bold green] ~{report.total_dead_lines} lines\n\n"
        f"[dim]NOTE: This audit is 100% READ-ONLY. No files have been deleted or modified.[/dim]"
    )
    console.print(Panel.fit(summary_panel, title="⬢ Safe Dead Code Audit Summary", border_style="cyan"))
