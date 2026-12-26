from __future__ import annotations

import os
import sys

import pytest

from uniexec.adapters import build_prelude_rpc_stubs, build_uniforge_host_actions
from uniexec.audit import InMemoryAuditSink
from uniexec.backend import BackendResult
from uniexec.broker import CapabilityBroker
from uniexec.capabilities import CapabilityAuthority
from uniexec.compat import CompatUniExecEngine, get_compat_engine
from uniexec.models import ExecutionRequest
from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig
from uniexec.policy import ExecutionPolicy, PolicyBroker
from uniexec.runtime import _resolve_sandbox_python
from uniexec.session import ExecutionSessionManager


class _EchoResultBackend:
    def execute(self, request: ExecutionRequest) -> BackendResult:
        return BackendResult(
            stdout='hello\n__UNIEXEC2_RESULT__:{"answer": 42}\n',
            stderr="",
            duration_ms=3.5,
        )


def test_build_uniforge_host_actions_covers_all_13_prelude_tools() -> None:
    actions = build_uniforge_host_actions()
    action_ids = {action.action_id for action in actions}
    assert action_ids == {
        "memory.recall",
        "memory.store_fact",
        "verify.code_gate",
        "beacon.get",
        "beacon.check_drift",
        "research.consult_scientist",
        "research.query_papers",
        "council.convene",
        "repo.git_diff_summary",
        "bus.publish_event",
        "bus.query_constraints",
        "bus.acquire_lease",
        "bus.release_lease",
    }
    stubs = build_prelude_rpc_stubs()
    for fn_name in (
        "def memory_recall(",
        "def memory_store_fact(",
        "def verify_code_gate(",
        "def get_beacon(",
        "def check_drift(",
        "def consult_scientist(",
        "def query_research_papers(",
        "def convene_council(",
        "def git_diff_summary(",
        "def bus_publish_event(",
        "def bus_query_constraints(",
        "def bus_acquire_lease(",
        "def bus_release_lease(",
    ):
        assert fn_name in stubs
    compile(stubs, "<uniexec-prelude-stubs>", "exec")


def test_compat_engine_without_backend_fails_closed() -> None:
    compat = get_compat_engine()
    res = compat.execute("result = 1 + 1")
    assert res.status == "BLOCKED"
    assert res.result is None
    doc = compat.doctor()
    assert doc["is_healthy"] is False
    assert doc["backend"] == "unconfigured"


def test_compat_engine_extracts_structured_result_and_stdout() -> None:
    compat = CompatUniExecEngine(backend=_EchoResultBackend())
    res = compat.execute("print('hello')\nresult = {'answer': 42}")
    assert res.status == "SUCCESS"
    assert res.result == {"answer": 42}
    assert res.stdout == "hello\n"
    assert res.execution_time_ms == 3.5


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_compat_engine_with_prelude_rpc_adapters() -> None:
    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"live-compat-test-key-32-bytes-ok!", issuer_id="live-compat")
    actions = build_uniforge_host_actions(
        overrides={
            "beacon.get": lambda _args: {"active_milestone": "Phase-4-Verified"},
        }
    )
    broker = CapabilityBroker(authority, actions, audit_sink=audit)
    session_manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    policy = ExecutionPolicy(allowed_capabilities=frozenset({"beacon.read"}))
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=os.environ["UNIEXEC_LIVE_CGROUP_PARENT"],
            allow_unverified_for_testing=True,
            python_executable=_resolve_sandbox_python(),
        )
    )
    compat = CompatUniExecEngine(
        policy_broker=PolicyBroker(policy),
        backend=backend,
        audit_sink=audit,
        session_manager=session_manager,
    )
    res = compat.execute(
        "b = get_beacon()\nresult = {'milestone': b['active_milestone']}\nprint('compat-ok')",
        timeout_seconds=5.0,
        requested_capabilities=frozenset({"beacon.read"}),
        scope_by_capability={"beacon.read": "active"},
    )
    assert res.status == "SUCCESS"
    assert res.result == {"milestone": "Phase-4-Verified"}
    assert res.stdout.strip() == "compat-ok"
    doc = compat.doctor()
    assert doc["is_healthy"] is True
    assert doc["sandbox_micro_execution"] is True


def test_memory_store_fact_adapter_preserves_project_scope() -> None:
    from uniexec.adapters import (
        _default_memory_store_fact,
        register_memory_action_handlers,
    )

    received: dict[str, object] = {}

    def capture(args):
        received.update(args)
        return {"accepted": True}

    register_memory_action_handlers(store_fact=capture)
    try:
        result = _default_memory_store_fact(
            {
                "subject": "ScopedSubject",
                "predicate": "RELATES_TO",
                "target_object": "ScopedObject",
                "project_scope": "project-a",
            }
        )
    finally:
        register_memory_action_handlers()

    assert result == {"accepted": True}
    assert received["project_scope"] == "project-a"
