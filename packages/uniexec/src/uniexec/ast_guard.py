"""
UniExec Tier 1: Pre-Execution AST Safety Guard
==============================================
Inspects agent scripts at the AST level before spawning the container.
Blocks destructive calls, raw socket network exfiltration, and unsafe execution.
"""

import ast
import re
from typing import List
from uniexec.models import ASTGuardResult

FORBIDDEN_CALLS = {
    "eval": "Unsafe dynamic code evaluation",
    "exec": "Unsafe dynamic code execution",
    "compile": "Unsafe runtime code compilation",
    "__import__": "Direct low-level import",
    "getattr": "Dynamic attribute access disallowed in sandbox",
    "setattr": "Dynamic attribute mutation disallowed in sandbox",
    "delattr": "Dynamic attribute deletion disallowed in sandbox",
    "globals": "Global namespace inspection disallowed in sandbox",
    "locals": "Local namespace inspection disallowed in sandbox",
    "vars": "Namespace inspection disallowed in sandbox",
    "breakpoint": "Interactive debugger disallowed in sandbox",
    "system": "Shell command execution disallowed",
    "popen": "Pipe command execution disallowed",
}

FORBIDDEN_ATTRS = {
    "__subclasses__",
    "__globals__",
    "__builtins__",
    "__code__",
    "__closure__",
    "__mro__",
    "__bases__",
    "__class__",
    "__dict__",
    "__getattribute__",
    "__import__",
}

FORBIDDEN_MODULES = {
    "socket": "Network socket creation forbidden in sandbox",
    "urllib": "Direct HTTP request forbidden in sandbox",
    "requests": "Direct HTTP request forbidden in sandbox",
    "httpx": "Direct HTTP request forbidden in sandbox",
    "http": "Direct HTTP client/server forbidden in sandbox",
    "ftplib": "Direct FTP client forbidden in sandbox",
    "smtplib": "Direct SMTP client forbidden in sandbox",
    "poplib": "Direct POP3 client forbidden in sandbox",
    "imaplib": "Direct IMAP client forbidden in sandbox",
    "telnetlib": "Direct Telnet client forbidden in sandbox",
    "aiohttp": "Async HTTP client/server forbidden in sandbox",
    "websockets": "WebSocket network access forbidden in sandbox",
    "ssl": "Raw TLS/SSL socket access forbidden in sandbox",
    "xmlrpc": "XML-RPC network access forbidden in sandbox",
    "paramiko": "SSH/remote execution forbidden",
    "ctypes": "Direct memory access / C-FFI forbidden",
    "importlib": "Dynamic module loading forbidden in sandbox",
    "subprocess": "Subprocess spawning forbidden in sandbox",
    "multiprocessing": "Process spawning forbidden in sandbox",
    "pty": "Pseudo-terminal spawning forbidden in sandbox",
    "builtins": "Direct builtins module access forbidden in sandbox",
}

DESTRUCTIVE_PATTERNS = [
    re.compile(r"\brm\s+-rf\s+[/~]"),
    re.compile(r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:"),  # fork bomb
    re.compile(r">\s*/dev/sd[a-z]"),
]


class ASTSafetyGuard:

    @staticmethod
    def inspect(script_code: str) -> ASTGuardResult:
        violations: List[str] = []

        if not script_code.strip():
            return ASTGuardResult(is_safe=True, violations=[])

        # 1. Regex check for destructive shell patterns in literals
        for pattern in DESTRUCTIVE_PATTERNS:
            if pattern.search(script_code):
                violations.append("DESTRUCTIVE_PATTERN: Destructive shell pattern detected in script content.")

        # 2. Parse AST
        try:
            tree = ast.parse(script_code)
        except SyntaxError as e:
            return ASTGuardResult(
                is_safe=False,
                violations=[f"SYNTAX_ERROR: Python syntax error at line {e.lineno}: {e.msg}"]
            )

        # 3. Walk AST nodes
        for node in ast.walk(tree):
            # Check dangerous dunder / sandbox-escape attributes
            if isinstance(node, ast.Attribute):
                if node.attr in FORBIDDEN_ATTRS:
                    violations.append(f"FORBIDDEN_ATTR: Attribute '{node.attr}' is disallowed in sandbox.")

            # Check function calls
            if isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr

                if func_name in FORBIDDEN_CALLS:
                    violations.append(f"FORBIDDEN_CALL: '{func_name}' is disallowed: {FORBIDDEN_CALLS[func_name]}")

            # Check imports
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    if root_mod in FORBIDDEN_MODULES:
                        violations.append(f"FORBIDDEN_IMPORT: Module '{root_mod}' is disallowed: {FORBIDDEN_MODULES[root_mod]}")

            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root_mod = node.module.split(".")[0]
                    if root_mod in FORBIDDEN_MODULES:
                        violations.append(f"FORBIDDEN_IMPORT: Module '{root_mod}' is disallowed: {FORBIDDEN_MODULES[root_mod]}")

        is_safe = len(violations) == 0
        return ASTGuardResult(is_safe=is_safe, violations=violations)
