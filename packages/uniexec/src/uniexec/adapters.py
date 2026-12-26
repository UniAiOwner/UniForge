"""Capability-gated host action adapters for UniForge tools (Phase 4)."""
from __future__ import annotations

import math
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from uniexec.broker import ActionHandler, Arguments, HostAction


def _require_nonempty_str(args: Arguments, key: str, *, max_len: int = 100_000) -> str:
    raw = args.get(key)
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"argument '{key}' must be a non-empty string")
    if len(raw) > max_len:
        raise ValueError(f"argument '{key}' exceeds max length {max_len}")
    return raw


def _validate_int_range(args: Arguments, key: str, *, default: int, minimum: int, maximum: int) -> int:
    raw = args.get(key, default)
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise TypeError(f"argument '{key}' must be an integer")
    if raw < minimum or raw > maximum:
        raise ValueError(f"argument '{key}' must be between {minimum} and {maximum}")
    return raw


def _validate_float_range(args: Arguments, key: str, *, default: float, minimum: float, maximum: float) -> float:
    raw = args.get(key, default)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise TypeError(f"argument '{key}' must be a number")
    val = float(raw)
    if not math.isfinite(val) or val < minimum or val > maximum:
        raise ValueError(f"argument '{key}' must be a finite number between {minimum} and {maximum}")
    return val


def _str_scope(key: str, default: str) -> Any:
    def _resolve(args: Arguments) -> str:
        raw = args.get(key)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
        return default

    return _resolve


_MEMORY_RECALL_HANDLER: ActionHandler | None = None
_MEMORY_STORE_FACT_HANDLER: ActionHandler | None = None
_GET_BEACON_HANDLER: ActionHandler | None = None
_CHECK_DRIFT_HANDLER: ActionHandler | None = None


def register_memory_action_handlers(
    *,
    recall: ActionHandler | None = None,
    store_fact: ActionHandler | None = None,
    get_beacon: ActionHandler | None = None,
    check_drift: ActionHandler | None = None,
) -> None:
    """Bind or clear composition-layer handlers for UniMemory RPC actions."""
    global _MEMORY_RECALL_HANDLER, _MEMORY_STORE_FACT_HANDLER, _GET_BEACON_HANDLER, _CHECK_DRIFT_HANDLER
    _MEMORY_RECALL_HANDLER = recall
    _MEMORY_STORE_FACT_HANDLER = store_fact
    _GET_BEACON_HANDLER = get_beacon
    _CHECK_DRIFT_HANDLER = check_drift


def _require_memory_handler(handler: ActionHandler | None, action_name: str) -> ActionHandler:
    if handler is None:
        raise RuntimeError(
            f"MEMORY_ADAPTER_NOT_WIRED: {action_name} requires composition-layer wiring "
            "(uniforge.composition.wire_execution_memory_bridge) or explicit override."
        )
    return handler


def _default_memory_recall(args: Arguments) -> str:
    query = _require_nonempty_str(args, "query", max_len=8_192)
    top_k = _validate_int_range(args, "top_k", default=5, minimum=1, maximum=100)
    handler = _require_memory_handler(_MEMORY_RECALL_HANDLER, "memory.recall")
    return str(handler({"query": query, "project_scope": args.get("project_scope"), "top_k": top_k}))


def _default_memory_store_fact(args: Arguments) -> dict[str, Any]:
    subject = _require_nonempty_str(args, "subject", max_len=2_048)
    predicate = _require_nonempty_str(args, "predicate", max_len=512)
    target_object = _require_nonempty_str(args, "target_object", max_len=16_384)
    confidence = _validate_float_range(args, "confidence", default=1.0, minimum=0.0, maximum=1.0)
    handler = _require_memory_handler(_MEMORY_STORE_FACT_HANDLER, "memory.store_fact")
    return dict(
        handler(
            {
                "subject": subject,
                "predicate": predicate,
                "target_object": target_object,
                "confidence": confidence,
                "project_scope": args.get("project_scope"),
            }
        )
    )


_VERIFY_CODE_GATE_HANDLER: ActionHandler | None = None


def register_verify_code_gate_handler(handler: ActionHandler | None) -> None:
    """Bind or clear the composition-layer handler for `verify.code_gate`."""
    global _VERIFY_CODE_GATE_HANDLER
    _VERIFY_CODE_GATE_HANDLER = handler


def get_verify_code_gate_handler() -> ActionHandler | None:
    """Return the currently bound `verify.code_gate` handler, if any."""
    return _VERIFY_CODE_GATE_HANDLER


def _default_verify_code_gate(args: Arguments) -> str:
    code_text = args.get("code_text")
    if not isinstance(code_text, str):
        raise TypeError("argument 'code_text' must be a string")
    if len(code_text) > 1_048_576:
        raise ValueError("argument 'code_text' exceeds max length 1048576")
    filename = str(args.get("filename", "code.py")).strip() or "code.py"
    if len(filename) > 512:
        raise ValueError("argument 'filename' exceeds max length 512")

    handler = _VERIFY_CODE_GATE_HANDLER
    if handler is None:
        raise RuntimeError(
            "VERIFY_GATE_NOT_WIRED: verify.code_gate requires composition-layer wiring "
            "(uniforge.composition.wire_execution_verification_bridge) or explicit override."
        )
    return str(handler(args))


def _default_get_beacon(args: Arguments) -> dict[str, Any]:
    handler = _require_memory_handler(_GET_BEACON_HANDLER, "beacon.get")
    return dict(handler(args))


def _default_check_drift(args: Arguments) -> dict[str, Any]:
    handler = _require_memory_handler(_CHECK_DRIFT_HANDLER, "beacon.check_drift")
    return dict(handler(args))


def _default_consult_scientist(args: Arguments) -> dict[str, Any]:
    engine_root = str(Path.home() / ".unicortex" / "engine")
    scientist_dir = str(Path(engine_root) / "ai_scientist")
    if scientist_dir not in sys.path:
        sys.path.insert(0, scientist_dir)
    from ai_scientist_agent import consult_scientist

    return dict(
        consult_scientist(
            inquiry=str(args["inquiry"]),
            domain_context=args.get("domain_context"),
        )
    )


def _default_query_research_papers(args: Arguments) -> list[dict[str, Any]]:
    query = _require_nonempty_str(args, "query", max_len=8_192)
    top_k = _validate_int_range(args, "top_k", default=5, minimum=1, maximum=100)

    engine_root = str(Path.home() / ".unicortex" / "engine")
    scientist_dir = str(Path(engine_root) / "ai_scientist")
    if scientist_dir not in sys.path:
        sys.path.insert(0, scientist_dir)
    from research_index_engine import query_research_papers

    return list(
        query_research_papers(
            query_text=query,
            category=args.get("category"),
            top_k=top_k,
        )
    )


def _default_convene_council(args: Arguments) -> dict[str, Any]:
    engine_root = str(Path.home() / ".unicortex" / "engine")
    councils_dir = str(Path(engine_root) / "councils")
    if councils_dir not in sys.path:
        sys.path.insert(0, councils_dir)
    from sovereign_councils_engine import convene_council, convene_plenary

    council_name = str(args["council_name"])
    topic = str(args["proposal_topic"])
    spec = str(args["proposal_code_or_spec"])
    if council_name.strip().upper() == "PLENARY":
        return dict(convene_plenary(proposal_topic=topic, proposal_code_or_spec=spec))
    return dict(
        convene_council(
            council_name=council_name,
            proposal_topic=topic,
            proposal_code_or_spec=spec,
        )
    )


def _default_git_diff_summary(args: Arguments) -> dict[str, Any]:
    repo_path = Path(str(args["repo_path"]))
    if not repo_path.exists() or not (repo_path / ".git").exists():
        return {"error": f"Invalid git repo: {repo_path}"}
    st = subprocess.run(
        ["git", "-C", str(repo_path), "status", "--short"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    lines = [line.strip() for line in st.stdout.strip().split("\n") if line.strip()]
    return {
        "total_changed": len(lines),
        "files": lines[:10],
        "truncated": len(lines) > 10,
    }


def _default_bus_publish_event(args: Arguments) -> dict[str, Any]:
    topic = _require_nonempty_str(args, "topic", max_len=256)
    payload = args.get("payload")
    if not isinstance(payload, Mapping):
        raise TypeError("argument 'payload' must be a mapping")
    priority = str(args.get("priority", "NORMAL")).upper()
    if priority not in {"LOW", "NORMAL", "HIGH", "CRITICAL", "EMERGENCY"}:
        raise ValueError(f"invalid event priority: {priority}")

    from unibus import EventPriority, UniBus

    if not hasattr(EventPriority, priority):
        raise ValueError(f"invalid event priority: {priority}")
    p_enum = getattr(EventPriority, priority)
    rec = UniBus().publish_event(topic, dict(payload), priority=p_enum)
    return dict(rec.model_dump())


def _default_bus_query_constraints(args: Arguments) -> list[dict[str, Any]]:
    from unibus import UniBus

    items = UniBus().list_constraints(domain=args.get("domain"))
    return [dict(c.model_dump()) for c in items]


def _default_bus_acquire_lease(args: Arguments) -> dict[str, Any]:
    resource_id = _require_nonempty_str(args, "resource_id", max_len=512)
    owner_agent = str(args.get("owner_agent", "code_mode")).strip() or "code_mode"
    if len(owner_agent) > 256:
        raise ValueError("argument 'owner_agent' exceeds max length 256")
    ttl_seconds = _validate_int_range(args, "ttl_seconds", default=60, minimum=1, maximum=86_400)

    from unibus import UniBus

    ok, lease, reason = UniBus().acquire_lease(
        resource_id,
        owner_agent,
        ttl_seconds=ttl_seconds,
    )
    return {
        "success": ok,
        "reason": reason,
        "lease": dict(lease.model_dump()) if lease else None,
    }


def _default_bus_release_lease(args: Arguments) -> bool:
    resource_id = _require_nonempty_str(args, "resource_id", max_len=512)

    from unibus import UniBus

    return bool(
        UniBus().release_lease(
            resource_id,
            owner_agent=args.get("owner_agent", "code_mode"),
        )
    )


_ADAPTER_SPECS: tuple[tuple[str, str, Any, ActionHandler], ...] = (
    ("memory.recall", "memory.read", _str_scope("project_scope", "default"), _default_memory_recall),
    ("memory.store_fact", "memory.write", _str_scope("subject", "default"), _default_memory_store_fact),
    ("verify.code_gate", "verify.run", _str_scope("filename", "code.py"), _default_verify_code_gate),
    ("beacon.get", "beacon.read", lambda _args: "active", _default_get_beacon),
    ("beacon.check_drift", "beacon.read", _str_scope("target_path", "active"), _default_check_drift),
    (
        "research.consult_scientist",
        "research.read",
        _str_scope("domain_context", "general"),
        _default_consult_scientist,
    ),
    ("research.query_papers", "research.read", _str_scope("category", "all"), _default_query_research_papers),
    ("council.convene", "council.consult", _str_scope("council_name", "PLENARY"), _default_convene_council),
    ("repo.git_diff_summary", "workspace.read", _str_scope("repo_path", "."), _default_git_diff_summary),
    ("bus.publish_event", "event.publish", _str_scope("topic", "default"), _default_bus_publish_event),
    ("bus.query_constraints", "bus.read", _str_scope("domain", "all"), _default_bus_query_constraints),
    ("bus.acquire_lease", "lease.acquire", _str_scope("resource_id", "default"), _default_bus_acquire_lease),
    ("bus.release_lease", "lease.release", _str_scope("resource_id", "default"), _default_bus_release_lease),
)


def build_uniforge_host_actions(
    overrides: Mapping[str, ActionHandler] | None = None,
) -> tuple[HostAction, ...]:
    """Build capability-gated HostAction adapters for all 13 V1 prelude tools."""
    override_map = overrides or {}
    return tuple(
        HostAction(
            action_id=action_id,
            capability=capability,
            resolve_scope=resolver,
            handler=override_map.get(action_id, default_handler),
        )
        for action_id, capability, resolver, default_handler in _ADAPTER_SPECS
    )


_PRELUDE_RPC_STUBS = """\
def memory_recall(query, project_scope=None, top_k=5):
    return uniexec_rpc('memory.recall', {'query': query, 'project_scope': project_scope, 'top_k': top_k})
def memory_store_fact(subject, predicate, target_object, confidence=1.0, project_scope=None):
    return uniexec_rpc('memory.store_fact', {'subject': subject, 'predicate': predicate, 'target_object': target_object, 'confidence': confidence, 'project_scope': project_scope})
def verify_code_gate(code_text, filename='code.py', test_path=None):
    return uniexec_rpc('verify.code_gate', {'code_text': code_text, 'filename': filename, 'test_path': test_path})
def get_beacon(project_scope=None):
    return uniexec_rpc('beacon.get', {'project_scope': project_scope})
def check_drift(target_path=None, intent_summary='', project_scope=None):
    return uniexec_rpc('beacon.check_drift', {'target_path': target_path, 'intent_summary': intent_summary, 'project_scope': project_scope})
def consult_scientist(inquiry, domain_context=None):
    return uniexec_rpc('research.consult_scientist', {'inquiry': inquiry, 'domain_context': domain_context})
def query_research_papers(query, category=None, top_k=5):
    return uniexec_rpc('research.query_papers', {'query': query, 'category': category, 'top_k': top_k})
def convene_council(council_name, proposal_topic, proposal_code_or_spec):
    return uniexec_rpc('council.convene', {'council_name': council_name, 'proposal_topic': proposal_topic, 'proposal_code_or_spec': proposal_code_or_spec})
def git_diff_summary(repo_path):
    return uniexec_rpc('repo.git_diff_summary', {'repo_path': repo_path})
def bus_publish_event(topic, payload, priority='NORMAL'):
    return uniexec_rpc('bus.publish_event', {'topic': topic, 'payload': payload, 'priority': priority})
def bus_query_constraints(domain=None):
    return uniexec_rpc('bus.query_constraints', {'domain': domain})
def bus_acquire_lease(resource_id, owner_agent='code_mode', ttl_seconds=60):
    return uniexec_rpc('bus.acquire_lease', {'resource_id': resource_id, 'owner_agent': owner_agent, 'ttl_seconds': ttl_seconds})
def bus_release_lease(resource_id, owner_agent='code_mode'):
    return uniexec_rpc('bus.release_lease', {'resource_id': resource_id, 'owner_agent': owner_agent})"""


def build_prelude_rpc_stubs() -> str:
    """Return Python stubs that route V1 prelude calls over uniexec_rpc."""
    return _PRELUDE_RPC_STUBS
