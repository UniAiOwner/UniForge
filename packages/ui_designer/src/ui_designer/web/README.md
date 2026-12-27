# `ui_designer.web` — UniUI-AST & Web TypeScript Compiler

Platform-neutral `UniUI-AST` (`ast.py`) and `@unidesign/web-sdk` TypeScript/CSS lowering (`compiler.py`) enforcing Law ACC-001 (integer paise via `formatPaiseINR`, zero `Float`/`Double` currency arithmetic).

## Modules
- `ast.py` — `UniUiAstNode`, `UniUiAstScreen`, `UniUiAstTree`, `build_uniui_ast`
- `compiler.py` — `WebTypeScriptCompiler`, `WebCompilationResult`, `check_law_acc_001_typescript`
- `__init__.py` — Public package exports
