"""Capability-gated host action adapters for UniForge tools (Phase 4)."""
from __future__ import annotations

import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from uniexec2.broker import ActionHandler, Arguments, HostAction


def _str_scope(key: str, default: str) -> Any:
    def _resolve(args: Arguments) -> str:
        raw = args.get(key)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
        return default

    return _resolve


def _default_memory_recall(args: Arguments) -> str:
    from unimemory.engine import get_engine

    res = get_engine().recall(
        query=str(args["query"]),
        project_scope=args.get("project_scope"),
        top_k=int(args.get("top_k", 5)),
    )
    return str(res.to_readable_summary())


def _default_memory_store_fact(args: Arguments) -> dict[str, Any]:
    from unimemory.engine import get_engine

    return dict(
        get_engine().store_fact(
            subject=str(args["subject"]),
            predicate=str(args["predicate"]),
            target_object=str(args["target_object"]),
            confidence=float(args.get("confidence", 1.0)),
        )
    )


def _default_verify_code_gate(args: Arguments) -> str:
    from univerify.gatekeeper import Gatekeeper

    res = Gatekeeper().verify_code(
        code_text=str(args["code_text"]),
        filename=str(args.get("filename", "code.py")),
        test_path=args.get("test_path"),
    )
    return str(res.to_readable_summary())


def _default_get_beacon(_args: Arguments) -> dict[str, Any]:
    from unimemory.engine import get_engine

    beacon = get_engine().get_beacon()
    if not beacon:
        return {"status": "NONE"}
    return dict(beacon.model_dump())


def _default_check_drift(args: Arguments) -> dict[str, Any]:
    from unimemory.engine import get_engine

    res = get_engine().check_drift(
        target_path=args.get("target_path"),
        intent_summary=str(args.get("intent_summary", "")),
    )
    return dict(res.model_dump())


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
    engine_root = str(Path.home() / ".unicortex" / "engine")
    scientist_dir = str(Path(engine_root) / "ai_scientist")
    if scientist_dir not in sys.path:
        sys.path.insert(0, scientist_dir)
    from research_index_engine import query_research_papers

    return list(
        query_research_papers(
            query_text=str(args["query"]),
            category=args.get("category"),
            top_k=int(args.get("top_k", 5)),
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
    from unibus import EventPriority, UniBus

    priority = str(args.get("priority", "NORMAL")).upper()
    p_enum = getattr(EventPriority, priority, EventPriority.NORMAL)
    rec = UniBus().publish_event(str(args["topic"]), dict(args["payload"]), priority=p_enum)
    return dict(rec.model_dump())


def _default_bus_query_constraints(args: Arguments) -> list[dict[str, Any]]:
    from unibus import UniBus

    items = UniBus().list_constraints(domain=args.get("domain"))
    return [dict(c.model_dump()) for c in items]


def _default_bus_acquire_lease(args: Arguments) -> dict[str, Any]:
    from unibus import UniBus

    ok, lease, reason = UniBus().acquire_lease(
        str(args["resource_id"]),
        str(args.get("owner_agent", "code_mode")),
        ttl_seconds=int(args.get("ttl_seconds", 60)),
    )
    return {
        "success": ok,
        "reason": reason,
        "lease": dict(lease.model_dump()) if lease else None,
    }


def _default_bus_release_lease(args: Arguments) -> bool:
    from unibus import UniBus

    return bool(
        UniBus().release_lease(
            str(args["resource_id"]),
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


def build_prelude_rpc_stubs() -> str:
    """Return Python stubs that route V1 prelude calls over uniexec_rpc."""
    return "\n".join([
        "def memory_recall(query, project_scope=None, top_k=5):",
        "    return uniexec_rpc('memory.recall', {'query': query, 'project_scope': project_scope, 'top_k': top_k})",
        "def memory_store_fact(subject, predicate, target_object, confidence=1.0):",
        "    return uniexec_rpc('memory.store_fact', {'subject': subject, 'predicate': predicate, 'target_object': target_object, 'confidence': confidence})",
        "def verify_code_gate(code_text, filename='code.py', test_path=None):",
        "    return uniexec_rpc('verify.code_gate', {'code_text': code_text, 'filename': filename, 'test_path': test_path})",
        "def get_beacon():",
        "    return uniexec_rpc('beacon.get', {})",
        "def check_drift(target_path=None, intent_summary=''):",
        "    return uniexec_rpc('beacon.check_drift', {'target_path': target_path, 'intent_summary': intent_summary})",
        "def consult_scientist(inquiry, domain_context=None):",
        "    return uniexec_rpc('research.consult_scientist', {'inquiry': inquiry, 'domain_context': domain_context})",
        "def query_research_papers(query, category=None, top_k=5):",
        "    return uniexec_rpc('research.query_papers', {'query': query, 'category': category, 'top_k': top_k})",
        "def convene_council(council_name, proposal_topic, proposal_code_or_spec):",
        "    return uniexec_rpc('council.convene', {'council_name': council_name, 'proposal_topic': proposal_topic, 'proposal_code_or_spec': proposal_code_or_spec})",
        "def git_diff_summary(repo_path):",
        "    return uniexec_rpc('repo.git_diff_summary', {'repo_path': repo_path})",
        "def bus_publish_event(topic, payload, priority='NORMAL'):",
        "    return uniexec_rpc('bus.publish_event', {'topic': topic, 'payload': payload, 'priority': priority})",
        "def bus_query_constraints(domain=None):",
        "    return uniexec_rpc('bus.query_constraints', {'domain': domain})",
        "def bus_acquire_lease(resource_id, owner_agent='code_mode', ttl_seconds=60):",
        "    return uniexec_rpc('bus.acquire_lease', {'resource_id': resource_id, 'owner_agent': owner_agent, 'ttl_seconds': ttl_seconds})",
        "def bus_release_lease(resource_id, owner_agent='code_mode'):",
        "    return uniexec_rpc('bus.release_lease', {'resource_id': resource_id, 'owner_agent': owner_agent})",
    ])
