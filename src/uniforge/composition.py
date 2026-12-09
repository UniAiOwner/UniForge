"""
UniForge Composition Layer (`Option B` Integration Root).

Wires cross-module execution (`UniExec`) and verification (`UniVerify`)
without introducing circular imports between core packages:

    UniExec -> UniForge Composition <- UniVerify
"""

from __future__ import annotations

from collections.abc import Mapping

from uniexec.adapters import (
    build_uniforge_host_actions,
    register_verify_code_gate_handler,
)
from uniexec.broker import ActionHandler, Arguments, HostAction
from univerify.gatekeeper import Gatekeeper


def verify_code_gate_with_univerify(args: Arguments) -> str:
    """Composition-layer handler bridging `verify.code_gate` RPC to `UniVerify.Gatekeeper`."""
    code_text = args.get("code_text")
    if not isinstance(code_text, str):
        raise TypeError("argument 'code_text' must be a string")
    if len(code_text) > 1_048_576:
        raise ValueError("argument 'code_text' exceeds max length 1048576")
    filename = str(args.get("filename", "code.py")).strip() or "code.py"
    if len(filename) > 512:
        raise ValueError("argument 'filename' exceeds max length 512")

    res = Gatekeeper().verify_code(
        code_text=code_text,
        filename=filename,
        test_path=args.get("test_path"),
    )
    return str(res.to_readable_summary())


def wire_execution_verification_bridge() -> ActionHandler:
    """Register UniVerify Gatekeeper into UniExec's `verify.code_gate` slot."""
    register_verify_code_gate_handler(verify_code_gate_with_univerify)
    return verify_code_gate_with_univerify


def build_composed_host_actions(
    overrides: Mapping[str, ActionHandler] | None = None,
) -> tuple[HostAction, ...]:
    """Ensure composition bridge is wired and return all 13 UniForge HostActions."""
    wire_execution_verification_bridge()
    return build_uniforge_host_actions(overrides=overrides)
