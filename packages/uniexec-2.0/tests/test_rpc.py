from __future__ import annotations

import json
import socket
import struct
import threading

import pytest

from uniexec2.audit import InMemoryAuditSink
from uniexec2.broker import CapabilityBroker, HostAction
from uniexec2.capabilities import CapabilityAuthority
from uniexec2.models import ExecutionRequest
from uniexec2.policy import DecisionEffect, PolicyDecision
from uniexec2.rpc import (
    HostRPCTransport,
    RPCProtocolError,
    RPCRemoteError,
    WorkloadRPCClient,
    create_rpc_socketpair,
    recv_frame,
    send_frame,
)
from uniexec2.session import ExecutionSessionManager


def make_session(handler=None):
    authority = CapabilityAuthority(b"r" * 32, issuer_id="rpc-host")
    audit = InMemoryAuditSink()
    action = HostAction(
        action_id="workspace.read_file",
        capability="workspace.read",
        resolve_scope=lambda args: args["scope"],
        handler=handler or (lambda args: {"text": "hello"}),
    )
    broker = CapabilityBroker(authority, [action], audit_sink=audit)
    request = ExecutionRequest(
        source="pass",
        actor_id="trusted-actor",
        task_id="trusted-task",
        requested_capabilities=frozenset({"workspace.read"}),
    )
    decision = PolicyDecision(
        decision_id="rpc-decision",
        effect=DecisionEffect.ALLOW,
        policy_version="rpc-test",
        granted_capabilities=frozenset({"workspace.read"}),
        actor_id="trusted-actor",
        task_id="trusted-task",
    )
    manager = ExecutionSessionManager(
        authority=authority,
        broker=broker,
        audit_sink=audit,
        grant_ttl_seconds=60,
    )
    session = manager.open(
        request,
        decision,
        {"workspace.read": "/workspace/project-a"},
    )
    session.activate()
    return session, audit


def request_frame(request):
    return json.dumps(request, separators=(",", ":")).encode()


def exchange(transport, request):
    host, peer = socket.socketpair()
    errors = []

    def serve():
        try:
            transport.serve_connection(host)
        except Exception as exc:  # noqa: BLE001 - capture worker-thread failures for assertions  # surfaced in the test thread
            errors.append(exc)
        finally:
            host.close()

    thread = threading.Thread(target=serve)
    thread.start()
    send_frame(peer, request_frame(request))
    response = recv_frame(peer)
    peer.close()
    thread.join(timeout=2)
    assert not thread.is_alive()
    return json.loads(response), errors


def test_rpc_dispatches_only_action_and_arguments_through_bound_session():
    session, audit = make_session()
    transport = HostRPCTransport(session)
    response, errors = exchange(
        transport,
        {
            "request_id": "req-1",
            "action_id": "workspace.read_file",
            "arguments": {"scope": "/workspace/project-a"},
        },
    )
    assert errors == []
    assert response == {"request_id": "req-1", "ok": True, "result": {"text": "hello"}}
    action_records = [r for r in audit.snapshot() if r.event_type == "HOST_ACTION"]
    assert all(r.actor_id == "trusted-actor" and r.task_id == "trusted-task" for r in action_records)


@pytest.mark.parametrize("extra", [
    {"actor_id": "attacker"},
    {"task_id": "other-task"},
    {"session_id": "forged"},
    {"grant_token": "forged"},
])
def test_rpc_rejects_identity_and_grant_fields(extra):
    session, _ = make_session()
    transport = HostRPCTransport(session)
    host, peer = socket.socketpair()
    errors = []

    def serve():
        try:
            transport.serve_connection(host)
        except Exception as exc:  # noqa: BLE001 - capture worker-thread failures for assertions
            errors.append(exc)
        finally:
            host.close()

    thread = threading.Thread(target=serve)
    thread.start()
    request = {
        "request_id": "req-2",
        "action_id": "workspace.read_file",
        "arguments": {"scope": "/workspace/project-a"},
        **extra,
    }
    send_frame(peer, request_frame(request))
    peer.shutdown(socket.SHUT_WR)
    peer.close()
    thread.join(timeout=2)
    assert errors and isinstance(errors[0], RPCProtocolError)


def test_rpc_rejects_unknown_action_without_invoking_handler():
    calls = []
    session, _ = make_session(lambda args: calls.append(args))
    response, errors = exchange(
        HostRPCTransport(session),
        {"request_id": "req-3", "action_id": "unknown.action", "arguments": {}},
    )
    assert errors == []
    assert response["ok"] is False
    assert response["error"]["code"] == "ACTION_DENIED"
    assert calls == []


def test_rpc_closes_on_duplicate_json_keys():
    session, _ = make_session()
    transport = HostRPCTransport(session)
    host, peer = socket.socketpair()
    errors = []

    def serve():
        try:
            transport.serve_connection(host)
        except Exception as exc:  # noqa: BLE001 - capture worker-thread failures for assertions
            errors.append(exc)
        finally:
            host.close()

    thread = threading.Thread(target=serve)
    thread.start()
    payload = b'{"request_id":"a","request_id":"b","action_id":"workspace.read_file","arguments":{}}'
    send_frame(peer, payload)
    peer.shutdown(socket.SHUT_WR)
    peer.close()
    thread.join(timeout=2)
    assert errors and isinstance(errors[0], RPCProtocolError)


def test_frame_reader_rejects_oversized_length_before_reading_body():
    host, peer = socket.socketpair()
    peer.sendall(struct.pack("!I", 1024))
    with pytest.raises(RPCProtocolError, match="frame length"):
        recv_frame(host, max_frame_bytes=512)
    host.close()
    peer.close()


def test_frame_reader_detects_truncated_payload():
    host, peer = socket.socketpair()
    peer.sendall(struct.pack("!I", 5) + b"ab")
    peer.shutdown(socket.SHUT_WR)
    with pytest.raises(RPCProtocolError, match="closed during"):
        recv_frame(host, max_frame_bytes=512)
    host.close()
    peer.close()


def test_response_size_is_bounded_and_sanitized():
    session, _ = make_session(lambda args: "x" * 2000)
    transport = HostRPCTransport(session, max_frame_bytes=512)
    response, errors = exchange(
        transport,
        {"request_id": "req-4", "action_id": "workspace.read_file", "arguments": {"scope": "/workspace/project-a"}},
    )
    assert errors == []
    assert response["ok"] is False
    assert response["request_id"] == "req-4"
    assert response["error"]["code"] == "RESULT_TOO_LARGE"


def test_transport_stops_when_session_is_closed():
    session, _ = make_session()
    session.close()
    host, peer = socket.socketpair()
    assert HostRPCTransport(session).serve_connection(host) == 0
    host.close()
    peer.close()


def test_constructor_rejects_unsafe_limits():
    session, _ = make_session()
    with pytest.raises(ValueError):
        HostRPCTransport(session, max_frame_bytes=2)
    with pytest.raises(ValueError):
        HostRPCTransport(session, max_requests=0)



def test_socketpair_is_local_and_non_inheritable():
    host, workload = create_rpc_socketpair()
    try:
        assert host.family == socket.AF_UNIX
        assert workload.family == socket.AF_UNIX
        assert host.get_inheritable() is False
        assert workload.get_inheritable() is False
    finally:
        host.close()
        workload.close()


def test_workload_client_round_trips_through_host_gateway():
    session, _ = make_session()
    host, workload = create_rpc_socketpair()
    errors = []

    def serve():
        try:
            HostRPCTransport(session).serve_connection(host)
        except Exception as exc:  # noqa: BLE001 - capture worker-thread failures for assertions
            errors.append(exc)
        finally:
            host.close()

    thread = threading.Thread(target=serve)
    thread.start()
    client = WorkloadRPCClient(workload)
    try:
        assert client.request(
            "workspace.read_file",
            {"scope": "/workspace/project-a"},
        ) == {"text": "hello"}
    finally:
        client.close()
        thread.join(timeout=2)
    assert not thread.is_alive()
    assert errors == []


def test_workload_client_surfaces_sanitized_remote_denial():
    session, _ = make_session()
    host, workload = create_rpc_socketpair()
    def serve():
        try:
            HostRPCTransport(session).serve_connection(host)
        finally:
            host.close()

    thread = threading.Thread(target=serve)
    thread.start()
    client = WorkloadRPCClient(workload)
    try:
        with pytest.raises(RPCRemoteError) as error:
            client.request("unknown.action", {})
        assert error.value.code == "ACTION_DENIED"
        assert "authorized" in str(error.value)
    finally:
        client.close()
        thread.join(timeout=2)


def test_workload_client_rejects_non_json_arguments_before_sending():
    host, workload = create_rpc_socketpair()
    client = WorkloadRPCClient(workload)
    try:
        with pytest.raises(RPCProtocolError, match="JSON-compatible"):
            client.request("workspace.read_file", {"scope": object()})
    finally:
        client.close()
        host.close()


def test_workload_client_rejects_invalid_response_correlation():
    with pytest.raises(RPCProtocolError, match="correlation"):
        WorkloadRPCClient._validate_response(
            {"request_id": "other", "ok": True, "result": {}},
            "expected",
        )


def test_workload_client_rejects_unsafe_configuration():
    host, workload = create_rpc_socketpair()
    try:
        with pytest.raises(ValueError):
            WorkloadRPCClient(workload, max_frame_bytes=1)
    finally:
        host.close()
        workload.close()

def test_workload_client_rejects_excessive_json_nesting_before_sending():
    host, workload = create_rpc_socketpair()
    client = WorkloadRPCClient(workload)
    nested = {}
    cursor = nested
    for _ in range(18):
        child = {}
        cursor["nested"] = child
        cursor = child
    try:
        with pytest.raises(RPCProtocolError, match="nesting"):
            client.request("workspace.read_file", nested)
    finally:
        client.close()
        host.close()


def test_host_transport_rejects_non_finite_json_numbers():
    session, _ = make_session()
    host, peer = socket.socketpair()
    errors = []

    def serve():
        try:
            HostRPCTransport(session).serve_connection(host)
        except Exception as exc:  # noqa: BLE001 - capture protocol failure for assertion
            errors.append(exc)
        finally:
            host.close()

    thread = threading.Thread(target=serve)
    thread.start()
    peer.sendall(struct.pack("!I", len(b'{"request_id":"n","action_id":"workspace.read_file","arguments":{"scope":NaN}}')) + b'{"request_id":"n","action_id":"workspace.read_file","arguments":{"scope":NaN}}')
    peer.shutdown(socket.SHUT_WR)
    peer.close()
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert errors and isinstance(errors[0], RPCProtocolError)
