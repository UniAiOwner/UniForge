"""UniUI-AST & Dual-Target Web TypeScript Compiler (Phase R3.4)."""

from ui_designer.web.ast import (
    UniUiAstNode,
    UniUiAstScreen,
    UniUiAstTree,
    UniUiNodeKind,
    build_uniui_ast,
)
from ui_designer.web.compiler import (
    WebCompilationResult,
    WebTypeScriptCompiler,
    check_law_acc_001_typescript,
)

__all__ = [
    "UniUiAstNode",
    "UniUiAstScreen",
    "UniUiAstTree",
    "UniUiNodeKind",
    "WebCompilationResult",
    "WebTypeScriptCompiler",
    "build_uniui_ast",
    "check_law_acc_001_typescript",
]
