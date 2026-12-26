# `univerify.analysis`

Four-layer static analysis engine (`UVM-R3`, `SCANNER_VERSION = "2.0.0"`, `DEFAULT_POLICY_VERSION = "2026.1"`): **Lexical -> Parser -> Semantic -> Normalized Report**.

## Modules

| File | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Exports `LayeredStaticAnalyzer`, `StaticAnalysisReport`, `StaticFinding`, `strip_code_comments_safe` |
| [`models.py`](models.py) | Pydantic contracts: `ParserCapability` (`LEXICAL`, `SYNTAX`, `AST`, `PSI`, `SEMANTIC`), `ParserStatus`, `ParserDiagnostic`, `ParserRequest`, `ParserResult`, `StaticFinding`, `StaticAnalysisReport` |
| [`lexical.py`](lexical.py) | Layer A: `SECRET_REGEXES` scanner (`scan_lexical_secrets`), `extract_scannable_lines`, and comment/string-aware `strip_code_comments_safe` (`_strip_python_comments` via `tokenize`, `_strip_c_family_comments` state machine) |
| [`parsers.py`](parsers.py) | Layer B: `detect_language`, `parse_python_ast` (stdlib `ast`), `parse_javascript_syntax` (`node --check`), `parse_kotlin_psi_isolated` (`uniexec-kotlin-psi` via `uniexec.parser_sandbox.run_isolated_parser`), `parse_typescript_ast_isolated` (`uniexec-typescript-ast`) |
| [`semantic_rules.py`](semantic_rules.py) | Layer C: `_analyze_python_semantic`, `_analyze_generic_non_python`, `_is_currency_name` (filters `_NON_CURRENCY_SUFFIXES`), `_annotation_uses_float`, `TAUTOLOGY_PATTERNS`, `VALID_ASSERTION_REGEX`, `TEST_DECL_REGEX` |
| [`orchestrator.py`](orchestrator.py) | Layer D: `LayeredStaticAnalyzer.analyze(code, filename=..., require_parser=False)` |

## Key Invariants & Behavior

- **Comment/String Separation**: Python suppression checks (`# type: ignore`, `# noqa`, `# pyright: ignore`) inspect `tokenize.COMMENT` tokens only, ignoring string literals and docstrings.
- **No Fake Parser Claims**: If `node`, `uniexec-kotlin-psi`, or `uniexec-typescript-ast` is unavailable, `StaticAnalysisReport.parser_available` is explicitly `False` (and `status="INCOMPLETE"` when `require_parser=True`) rather than claiming regex equals AST/PSI.
- **Isolated Non-Python Parsers**: Kotlin PSI and TypeScript Compiler API (`PARSE_ONLY`) execute inside Bubblewrap with SHA-256 runtime verification (`run_isolated_parser`), bounded 2 MiB input / 1 MiB output, and no host fallback.
- **Honest Limitations**: Java (`.java`) has no AST/compiler parser wired and runs lexical rules only (`parser_available=False`). Unsupported extensions emit `UNSUPPORTED-LANGUAGE` (`INFO`).
