"""
UniForge Composition Layer (Option B integration root).

Project-scoped UniMemory RPCs are routed only through an explicitly injected
UPIS ProjectRegistry. Unscoped legacy calls retain the global engine path.
"""
from __future__ import annotations

from collections.abc import Mapping
from contextlib import contextmanager
from typing import Iterator

from uniexec.adapters import (
    build_uniforge_host_actions,
    register_memory_action_handlers,
    register_verify_code_gate_handler,
)
from uniexec.broker import ActionHandler, Arguments, HostAction
from unimemory.engine import get_engine as get_unimemory_engine
from univerify.gatekeeper import Gatekeeper


@contextmanager
def _memory_engine_for_request(args: Arguments, project_registry=None) -> Iterator[object]:
    """Yield the global engine only for unscoped requests; scoped calls fail closed."""
    if "project_scope" not in args or args.get("project_scope") is None:
        yield get_unimemory_engine()
        return

    raw_scope = args.get("project_scope")
    if not isinstance(raw_scope, str) or not raw_scope.strip():
        raise ValueError("project_scope must be a non-empty registered project ID")
    if project_registry is None:
        raise PermissionError(
            "Project-scoped UniMemory access requires an explicitly configured ProjectRegistry"
        )
    with project_registry.open_project_engine(raw_scope.strip()) as engine:
        yield engine


def _build_memory_handlers(project_registry=None):
    def recall(args: Arguments) -> str:
        with _memory_engine_for_request(args, project_registry) as engine:
            result = engine.recall(
                query=str(args["query"]),
                project_scope=args.get("project_scope"),
                top_k=int(args.get("top_k", 5)),
            )
            return str(result.to_readable_summary())

    def store_fact(args: Arguments) -> dict:
        with _memory_engine_for_request(args, project_registry) as engine:
            return dict(engine.store_fact(
                subject=str(args["subject"]),
                predicate=str(args["predicate"]),
                target_object=str(args["target_object"]),
                confidence=float(args.get("confidence", 1.0)),
            ))

    def get_beacon(args: Arguments) -> dict:
        with _memory_engine_for_request(args, project_registry) as engine:
            beacon = engine.get_beacon()
            return {"status": "NONE"} if not beacon else dict(beacon.model_dump())

    def check_drift(args: Arguments) -> dict:
        with _memory_engine_for_request(args, project_registry) as engine:
            result = engine.check_drift(
                target_path=args.get("target_path"),
                intent_summary=str(args.get("intent_summary", "")),
            )
            return dict(result.model_dump())

    return recall, store_fact, get_beacon, check_drift


def wire_execution_memory_bridge(*, project_registry=None) -> None:
    """Wire memory RPC handlers with optional, explicit UPIS project routing."""
    recall, store_fact, get_beacon, check_drift = _build_memory_handlers(project_registry)
    register_memory_action_handlers(
        recall=recall,
        store_fact=store_fact,
        get_beacon=get_beacon,
        check_drift=check_drift,
    )


def verify_code_gate_with_univerify(args: Arguments) -> str:
    """Bridge verify.code_gate RPC to UniVerify Gatekeeper."""
    code_text = args.get("code_text")
    if not isinstance(code_text, str):
        raise TypeError("argument 'code_text' must be a string")
    if len(code_text) > 1_048_576:
        raise ValueError("argument 'code_text' exceeds max length 1048576")
    filename = str(args.get("filename", "code.py")).strip() or "code.py"
    if len(filename) > 512:
        raise ValueError("argument 'filename' exceeds max length 512")
    result = Gatekeeper().verify_code(
        code_text=code_text,
        filename=filename,
        test_path=args.get("test_path"),
    )
    return str(result.to_readable_summary())


def wire_execution_verification_bridge() -> ActionHandler:
    register_verify_code_gate_handler(verify_code_gate_with_univerify)
    return verify_code_gate_with_univerify


def build_composed_host_actions(
    overrides: Mapping[str, ActionHandler] | None = None,
    *,
    project_registry=None,
) -> tuple[HostAction, ...]:
    """Build all 13 host actions, injecting the UPIS registry when supplied."""
    wire_execution_verification_bridge()
    wire_execution_memory_bridge(project_registry=project_registry)
    return build_uniforge_host_actions(overrides=overrides)
