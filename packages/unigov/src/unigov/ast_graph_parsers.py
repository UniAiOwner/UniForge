"""AST graph data models, PageRank graph container, and multi-language parsers."""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

HAS_TREE_SITTER = False
ts_python_parser = None

try:
    import tree_sitter
    import tree_sitter_python

    py_lang = tree_sitter.Language(tree_sitter_python.language())
    ts_python_parser = tree_sitter.Parser(py_lang)
    HAS_TREE_SITTER = True
except Exception:
    HAS_TREE_SITTER = False


@dataclass
class SymbolTag:
    file_path: str
    name: str
    kind: str  # 'class', 'interface', 'function', 'method', 'property', 'object'
    line_no: int
    signature: str = ""
    docstring: Optional[str] = None
    supertypes: List[str] = field(default_factory=list)
    pagerank: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_path": self.file_path,
            "name": self.name,
            "kind": self.kind,
            "line_no": self.line_no,
            "signature": self.signature,
            "docstring": self.docstring,
            "supertypes": self.supertypes,
            "pagerank": round(self.pagerank, 6),
        }


@dataclass
class SymbolEdge:
    caller_symbol: str
    callee_symbol: str
    caller_file: str
    callee_file: Optional[str] = None
    relation: str = "CALLS"  # 'CALLS', 'INHERITS', 'IMPORTS'

    def to_dict(self) -> Dict[str, Any]:
        return {
            "caller_symbol": self.caller_symbol,
            "callee_symbol": self.callee_symbol,
            "caller_file": self.caller_file,
            "callee_file": self.callee_file,
            "relation": self.relation,
        }


@dataclass
class BlastRadiusReport:
    target_file: str
    target_symbol: Optional[str]
    upstream_callers: List[Dict[str, Any]]  # Dependents: who calls/imports this (steps 1..3)
    downstream_callees: List[Dict[str, Any]]  # Dependencies: what does this call (steps 1..3)
    impacted_files: List[str]
    risk_level: str  # 'LOW', 'MEDIUM', 'HIGH'
    risk_summary: str
    depth_reached: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_file": self.target_file,
            "target_symbol": self.target_symbol,
            "upstream_callers": self.upstream_callers,
            "downstream_callees": self.downstream_callees,
            "impacted_files": self.impacted_files,
            "risk_level": self.risk_level,
            "risk_summary": self.risk_summary,
            "depth_reached": self.depth_reached,
        }


class ProjectASTGraph:
    """Maintains project symbol definitions, inter-symbol caller edges, and PageRank scores."""

    def __init__(self, project_root: Path):
        self.project_root = Path(project_root).resolve()
        self.symbols: Dict[str, SymbolTag] = {}  # key: "file_path::name"
        self.edges: List[SymbolEdge] = []
        self.file_symbols: Dict[str, List[SymbolTag]] = defaultdict(list)
        self.symbol_to_file: Dict[str, str] = {}
        self.forward_graph: Dict[str, Set[str]] = defaultdict(set)  # caller -> set of callees
        self.reverse_graph: Dict[str, Set[str]] = defaultdict(set)  # callee -> set of callers

    def add_symbol(self, tag: SymbolTag) -> None:
        key = f"{tag.file_path}::{tag.name}"
        self.symbols[key] = tag
        self.file_symbols[tag.file_path].append(tag)
        self.symbol_to_file[tag.name] = tag.file_path

    def add_edge(self, edge: SymbolEdge) -> None:
        self.edges.append(edge)
        self.forward_graph[edge.caller_symbol].add(edge.callee_symbol)
        self.reverse_graph[edge.callee_symbol].add(edge.caller_symbol)

    def compute_pagerank(self, damping: float = 0.85, iterations: int = 20) -> None:
        """Computes PageRank centrality over the inter-symbol graph."""
        nodes = list(self.symbols.keys())
        N = len(nodes)
        if N == 0:
            return

        scores = {node: 1.0 / N for node in nodes}

        symbol_key_map = {}
        for k, v in self.symbols.items():
            symbol_key_map[v.name] = k
            symbol_key_map[k] = k

        for _ in range(iterations):
            new_scores = {}
            for node in nodes:
                tag = self.symbols[node]
                incoming = self.reverse_graph.get(tag.name, set())
                rank_sum = 0.0
                for inc_name in incoming:
                    inc_key = symbol_key_map.get(inc_name)
                    if inc_key and inc_key in scores:
                        out_count = len(self.forward_graph.get(inc_name, []))
                        if out_count > 0:
                            rank_sum += scores[inc_key] / out_count
                new_scores[node] = (1.0 - damping) / N + damping * rank_sum
            scores = new_scores

        max_score = max(scores.values()) if scores else 1.0
        for node, score in scores.items():
            self.symbols[node].pagerank = score / max_score if max_score > 0 else 0.0


def parse_python_file(file_path: Path, rel_path: str) -> Tuple[List[SymbolTag], List[SymbolEdge]]:
    """Extracts symbols and call edges from Python files using native AST & Tree-Sitter."""
    symbols: List[SymbolTag] = []
    edges: List[SymbolEdge] = []
    try:
        content = file_path.read_text(encoding="utf-8")
        tree = ast.parse(content, filename=str(file_path))
    except Exception:
        return symbols, edges

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            bases = [b.id for b in node.bases if isinstance(b, ast.Name)]
            doc = ast.get_docstring(node)
            tag = SymbolTag(
                file_path=rel_path,
                name=node.name,
                kind="class",
                line_no=node.lineno,
                signature=f"class {node.name}({', '.join(bases)})" if bases else f"class {node.name}",
                docstring=doc.split("\n")[0] if doc else None,
                supertypes=bases,
            )
            symbols.append(tag)
            for b in bases:
                edges.append(
                    SymbolEdge(
                        caller_symbol=node.name,
                        callee_symbol=b,
                        caller_file=rel_path,
                        relation="INHERITS",
                    )
                )

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
            args = [a.arg for a in node.args.args]
            doc = ast.get_docstring(node)
            sig = f"{prefix} {node.name}({', '.join(args)})"
            tag = SymbolTag(
                file_path=rel_path,
                name=node.name,
                kind="function",
                line_no=node.lineno,
                signature=sig,
                docstring=doc.split("\n")[0] if doc else None,
            )
            symbols.append(tag)

            for child in ast.walk(node):
                if isinstance(child, ast.Call):
                    callee = None
                    if isinstance(child.func, ast.Name):
                        callee = child.func.id
                    elif isinstance(child.func, ast.Attribute):
                        callee = child.func.attr
                    if callee and callee != node.name:
                        edges.append(
                            SymbolEdge(
                                caller_symbol=node.name,
                                callee_symbol=callee,
                                caller_file=rel_path,
                                relation="CALLS",
                            )
                        )

    return symbols, edges


def parse_kotlin_java_file(file_path: Path, rel_path: str) -> Tuple[List[SymbolTag], List[SymbolEdge]]:
    """Extracts symbols and call edges from Kotlin and Java source files."""
    symbols: List[SymbolTag] = []
    edges: List[SymbolEdge] = []
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except Exception:
        return symbols, edges

    current_class = None

    class_pat = re.compile(
        r"^\s*(?:@[\w\(\)\"=,\s]+\s+)*(?:public\s+|private\s+|internal\s+|open\s+|sealed\s+|data\s+)*(class|interface|object|enum\s+class)\s+([A-Za-z0-9_]+)(?:\s*\([^)]*\))?(?:\s*:\s*([^{]+))?"
    )
    fun_pat = re.compile(
        r"^\s*(?:@[\w\(\)\"=,\s]+\s+)*(?:public\s+|private\s+|internal\s+|protected\s+|override\s+|suspend\s+)*fun\s+([A-Za-z0-9_]+)\s*\(([^)]*)\)"
    )
    java_method_pat = re.compile(
        r"^\s*(?:public|private|protected)\s+(?:static\s+)?[\w<>,\[\]]+\s+([A-Za-z0-9_]+)\s*\(([^)]*)\)"
    )

    for i, line in enumerate(lines, 1):
        c_match = class_pat.search(line)
        if c_match:
            kind_raw, name, super_raw = c_match.groups()
            kind = "interface" if "interface" in kind_raw else "class"
            supertypes = []
            if super_raw:
                supertypes = [s.strip().split("(")[0].strip() for s in super_raw.split(",") if s.strip()]
            tag = SymbolTag(
                file_path=rel_path,
                name=name,
                kind=kind,
                line_no=i,
                signature=line.strip().split("{")[0].strip(),
                supertypes=supertypes,
            )
            symbols.append(tag)
            current_class = name
            for s in supertypes:
                edges.append(
                    SymbolEdge(
                        caller_symbol=name,
                        callee_symbol=s,
                        caller_file=rel_path,
                        relation="INHERITS",
                    )
                )
            continue

        f_match = fun_pat.search(line)
        if f_match:
            name, params = f_match.groups()
            sig = f"fun {name}({params.strip()})"
            tag = SymbolTag(
                file_path=rel_path,
                name=name,
                kind="method" if current_class else "function",
                line_no=i,
                signature=sig,
            )
            symbols.append(tag)
            if current_class:
                edges.append(
                    SymbolEdge(
                        caller_symbol=current_class,
                        callee_symbol=name,
                        caller_file=rel_path,
                        relation="CALLS",
                    )
                )
            continue

        j_match = java_method_pat.search(line)
        if j_match and not line.strip().startswith("new "):
            name, params = j_match.groups()
            if name not in ("if", "for", "while", "switch", "catch"):
                sig = f"{name}({params.strip()})"
                tag = SymbolTag(
                    file_path=rel_path,
                    name=name,
                    kind="method" if current_class else "function",
                    line_no=i,
                    signature=sig,
                )
                symbols.append(tag)
                if current_class:
                    edges.append(
                        SymbolEdge(
                            caller_symbol=current_class,
                            callee_symbol=name,
                            caller_file=rel_path,
                            relation="CALLS",
                        )
                    )

    return symbols, edges


def parse_typescript_javascript_file(file_path: Path, rel_path: str) -> Tuple[List[SymbolTag], List[SymbolEdge]]:
    """Extracts symbols and call edges from TypeScript and JavaScript files."""
    symbols: List[SymbolTag] = []
    edges: List[SymbolEdge] = []
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except Exception:
        return symbols, edges

    class_pat = re.compile(
        r"^\s*(?:export\s+)?(?:default\s+)?(class|interface)\s+([A-Za-z0-9_]+)(?:\s+extends\s+([A-Za-z0-9_]+))?"
    )
    fn_pat = re.compile(
        r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z0-9_]+)\s*\(([^)]*)\)"
    )
    arrow_pat = re.compile(
        r"^\s*(?:export\s+)?const\s+([A-Za-z0-9_]+)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>"
    )

    for i, line in enumerate(lines, 1):
        c_match = class_pat.search(line)
        if c_match:
            kind, name, base = c_match.groups()
            supertypes = [base] if base else []
            tag = SymbolTag(
                file_path=rel_path,
                name=name,
                kind="interface" if kind == "interface" else "class",
                line_no=i,
                signature=line.strip().split("{")[0].strip(),
                supertypes=supertypes,
            )
            symbols.append(tag)
            if base:
                edges.append(
                    SymbolEdge(
                        caller_symbol=name,
                        callee_symbol=base,
                        caller_file=rel_path,
                        relation="INHERITS",
                    )
                )
            continue

        fn_match = fn_pat.search(line) or arrow_pat.search(line)
        if fn_match:
            name, params = fn_match.groups()
            tag = SymbolTag(
                file_path=rel_path,
                name=name,
                kind="function",
                line_no=i,
                signature=f"{name}({params.strip()})",
            )
            symbols.append(tag)

    return symbols, edges
