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
    register_memory_action_handlers,
    register_verify_code_gate_handler,
)
from uniexec.broker import ActionHandler, Arguments, HostAction
from unimemory.engine import get_engine as get_unimemory_engine
from univerify.gatekeeper import Gatekeeper


def _memory_recall_with_unimemory(args: Arguments) -> str:
    res = get_unimemory_engine().recall(
        query=str(args["query"]),
        project_scope=args.get("project_scope"),
        top_k=int(args.get("top_k", 5)),
    )
    return str(res.to_readable_summary())


def _memory_store_fact_with_unimemory(args: Arguments) -> dict:
    return dict(
        get_unimemory_engine().store_fact(
            subject=str(args["subject"]),
            predicate=str(args["predicate"]),
            target_object=str(args["target_object"]),
            confidence=float(args.get("confidence", 1.0)),
        )
    )


def _get_beacon_with_unimemory(_args: Arguments) -> dict:
    beacon = get_unimemory_engine().get_beacon()
    if not beacon:
        return {"status": "NONE"}
    return dict(beacon.model_dump())


def _check_drift_with_unimemory(args: Arguments) -> dict:
    res = get_unimemory_engine().check_drift(
        target_path=args.get("target_path"),
        intent_summary=str(args.get("intent_summary", "")),
    )
    return dict(res.model_dump())


def wire_execution_memory_bridge() -> None:
    """Register UniMemory handlers into UniExec's memory/beacon RPC slots."""
    register_memory_action_handlers(
        recall=_memory_recall_with_unimemory,
        store_fact=_memory_store_fact_with_unimemory,
        get_beacon=_get_beacon_with_unimemory,
        check_drift=_check_drift_with_unimemory,
    )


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
    """Ensure composition bridges are wired and return all 13 UniForge HostActions."""
    wire_execution_verification_bridge()
    wire_execution_memory_bridge()
    return build_uniforge_host_actions(overrides=overrides)
