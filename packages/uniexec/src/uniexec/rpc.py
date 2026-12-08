"""Bounded, sequential JSON RPC transport for host-managed execution sessions.

The module provides a host gateway, a workload-side client, and a local socketpair
factory. It does not spawn workloads or expose actor/task identity or grants.
"""
from __future__ import annotations

import json
import math
import socket
import struct
import threading
import uuid
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from types import TracebackType
from typing import Any, Self

from uniexec.capabilities import CapabilityError
from uniexec.session import ExecutionSession

_HEADER = struct.Struct("!I")
_DEFAULT_MAX_FRAME_BYTES = 64 * 1024
_DEFAULT_MAX_REQUESTS = 128
_DEFAULT_TIMEOUT_SECONDS = 2.0
_DEFAULT_HANDLER_TIMEOUT_SECONDS = 5.0
_MAX_CONCURRENT_HOST_WORKERS = 16
_HOST_WORKER_SEMAPHORE = threading.BoundedSemaphore(_MAX_CONCURRENT_HOST_WORKERS)


class RPCProtocolError(ValueError):
    """Raised when an RPC frame or request violates the protocol."""


def _reject_constant(value: str) -> None:
    raise RPCProtocolError(f"non-finite JSON number is not allowed: {value}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise RPCProtocolError("duplicate JSON object key")
        result[key] = value
    return result


def _validate_json_value(value: Any, *, depth: int = 0) -> None:
    if depth > 16:
        raise RPCProtocolError("JSON nesting exceeds the maximum depth")
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        if not math.isfinite(value):
            raise RPCProtocolError("JSON numbers must be finite")
        return
    if isinstance(value, list):
        for item in value:
            _validate_json_value(item, depth=depth + 1)
        return
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise RPCProtocolError("JSON object keys must be strings")
        for item in value.values():
            _validate_json_value(item, depth=depth + 1)
        return
    raise RPCProtocolError("value is not JSON-compatible")


def _recv_exact(connection: socket.socket, size: int) -> bytes | None:
    chunks = bytearray()
    while len(chunks) < size:
        chunk = connection.recv(size - len(chunks))
        if not chunk:
            if not chunks:
                return None
            raise RPCProtocolError("connection closed during a frame")
        chunks.extend(chunk)
    return bytes(chunks)


def recv_frame(
    connection: socket.socket,
    *,
    max_frame_bytes: int = _DEFAULT_MAX_FRAME_BYTES,
) -> bytes | None:
    """Read one network-byte-order length-prefixed frame; None means clean EOF."""
    header = _recv_exact(connection, _HEADER.size)
    if header is None:
        return None
    (length,) = _HEADER.unpack(header)
    if length == 0 or length > max_frame_bytes:
        raise RPCProtocolError("frame length is outside the permitted range")
    payload = _recv_exact(connection, length)
    if payload is None:
        raise RPCProtocolError("missing frame payload")
    return payload


def send_frame(
    connection: socket.socket,
    payload: bytes,
    *,
    max_frame_bytes: int = _DEFAULT_MAX_FRAME_BYTES,
) -> None:
    if not isinstance(payload, bytes) or not payload or len(payload) > max_frame_bytes:
        raise RPCProtocolError("outgoing frame length is outside the permitted range")
    connection.sendall(_HEADER.pack(len(payload)) + payload)


class HostRPCTransport:
    """Serve bounded RPC requests over one already-established host-owned socket.

    Requests are processed sequentially. The transport never accepts identity,
    session IDs, capability names, or grant tokens from the peer.
    """

    def __init__(
        self,
        session: ExecutionSession,
        *,
        max_frame_bytes: int = _DEFAULT_MAX_FRAME_BYTES,
        max_requests: int = _DEFAULT_MAX_REQUESTS,
        timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
        handler_timeout_seconds: float = _DEFAULT_HANDLER_TIMEOUT_SECONDS,
    ) -> None:
        if not isinstance(session, ExecutionSession):
            raise TypeError("a host ExecutionSession is required")
        if type(max_frame_bytes) is not int or not 256 <= max_frame_bytes <= 1_048_576:
            raise ValueError("max_frame_bytes must be between 256 and 1048576")
        if type(max_requests) is not int or not 1 <= max_requests <= 10_000:
            raise ValueError("max_requests must be between 1 and 10000")
        if (
            type(timeout_seconds) not in (int, float)
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
            or timeout_seconds > 60
        ):
            raise ValueError("timeout_seconds must be finite and in (0, 60]")
        if (
            type(handler_timeout_seconds) not in (int, float)
            or not math.isfinite(handler_timeout_seconds)
            or handler_timeout_seconds <= 0
            or handler_timeout_seconds > 60
        ):
            raise ValueError("handler_timeout_seconds must be finite and in (0, 60]")
        self._session = session
        self._max_frame_bytes = max_frame_bytes
        self._max_requests = max_requests
        self._timeout_seconds = float(timeout_seconds)
        self._handler_timeout_seconds = float(handler_timeout_seconds)
        self._seen_request_ids: set[str] = set()

    def _dispatch_with_deadline(self, action_id: str, arguments: Mapping[str, Any]) -> Any:
        if not _HOST_WORKER_SEMAPHORE.acquire(blocking=False):
            raise FutureTimeoutError("Host RPC worker capacity saturated")
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="uniexec-rpc-handler")

        def _run() -> Any:
            try:
                return self._session.dispatch(action_id, arguments)
            finally:
                _HOST_WORKER_SEMAPHORE.release()

        future = executor.submit(_run)
        try:
            return future.result(timeout=self._handler_timeout_seconds)
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def serve_connection(self, connection: socket.socket) -> int:
        """Serve until EOF, session closure, timeout, or the request budget is met."""
        if not isinstance(connection, socket.socket):
            raise TypeError("connection must be a socket")
        handled = 0
        connection.settimeout(self._timeout_seconds)
        while handled < self._max_requests:
            if self._session.state.value != "ACTIVE":
                break
            frame = recv_frame(connection, max_frame_bytes=self._max_frame_bytes)
            if frame is None:
                break
            request_id: str | None = None
            try:
                request = json.loads(
                    frame.decode("utf-8"),
                    object_pairs_hook=_unique_object,
                    parse_constant=_reject_constant,
                )
                request_id = self._validate_request(request)
                if request_id in self._seen_request_ids:
                    raise RPCProtocolError("duplicate request_id replay rejected")
                self._seen_request_ids.add(request_id)
                result = self._dispatch_with_deadline(
                    request["action_id"],
                    request["arguments"],
                )
                response = {
                    "request_id": request_id,
                    "ok": True,
                    "result": result,
                }
                payload = self._encode_response(response)
            except (UnicodeDecodeError, json.JSONDecodeError, RPCProtocolError, RecursionError):
                # Malformed requests or replays are protocol violations: close the channel.
                raise RPCProtocolError("malformed RPC request")
            except CapabilityError:
                payload = self._encode_response({
                    "request_id": request_id,
                    "ok": False,
                    "error": {"code": "ACTION_DENIED", "message": "Action was not authorized"},
                })
            except FutureTimeoutError:
                payload = self._encode_response({
                    "request_id": request_id,
                    "ok": False,
                    "error": {"code": "ACTION_TIMEOUT", "message": "Host action timed out"},
                })
            except Exception:  # noqa: BLE001 - keep host exception details off the RPC boundary
                payload = self._encode_response({
                    "request_id": request_id,
                    "ok": False,
                    "error": {"code": "ACTION_FAILED", "message": "Host action failed"},
                })
            send_frame(connection, payload, max_frame_bytes=self._max_frame_bytes)
            handled += 1
        return handled

    @staticmethod
    def _validate_request(request: Any) -> str:
        if not isinstance(request, dict) or set(request) != {
            "request_id",
            "action_id",
            "arguments",
        }:
            raise RPCProtocolError("request must contain only request_id, action_id, arguments")
        request_id = request["request_id"]
        action_id = request["action_id"]
        arguments = request["arguments"]
        if (
            not isinstance(request_id, str)
            or not request_id
            or len(request_id) > 64
            or any(ord(char) < 0x21 or ord(char) > 0x7E for char in request_id)
        ):
            raise RPCProtocolError("request_id must be 1-64 printable ASCII characters")
        if (
            not isinstance(action_id, str)
            or not action_id
            or len(action_id) > 128
            or any(ord(char) < 0x21 or ord(char) > 0x7E for char in action_id)
        ):
            raise RPCProtocolError("action_id must be 1-128 printable ASCII characters")
        if not isinstance(arguments, dict):
            raise RPCProtocolError("arguments must be a JSON object")
        _validate_json_value(arguments)
        return request_id

    def _encode_response(self, response: Mapping[str, Any]) -> bytes:
        try:
            _validate_json_value(dict(response))
            payload = json.dumps(
                response,
                separators=(",", ":"),
                ensure_ascii=True,
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, RPCProtocolError, RecursionError):
            payload = self._encode_error_response(
                response.get("request_id"),
                "INVALID_RESULT",
                "Host result is not JSON-compatible",
            )
        if len(payload) > self._max_frame_bytes:
            payload = self._encode_error_response(
                response.get("request_id"),
                "RESULT_TOO_LARGE",
                "Host result exceeded the response limit",
            )
        return payload

    @staticmethod
    def _encode_error_response(request_id: Any, code: str, message: str) -> bytes:
        safe_request_id = request_id if isinstance(request_id, str) else None
        return json.dumps(
            {
                "request_id": safe_request_id,
                "ok": False,
                "error": {"code": code, "message": message},
            },
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("utf-8")


class RPCRemoteError(RuntimeError):
    """A sanitized error returned by the trusted host RPC gateway."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


def create_rpc_socketpair() -> tuple[socket.socket, socket.socket]:
    """Create a private local stream pair as (host endpoint, workload endpoint).

    Both descriptors are non-inheritable by default. A launcher must explicitly
    arrange descriptor preservation; this helper never changes process inheritance.
    """
    host_connection, workload_connection = socket.socketpair()
    host_connection.set_inheritable(False)
    workload_connection.set_inheritable(False)
    return host_connection, workload_connection


class WorkloadRPCClient:
    """Synchronous workload-side client for one already-connected RPC socket.

    Calls are serialized so request/response correlation is unambiguous. The client
    carries no actor, task, session, capability, or grant identity.
    """

    def __init__(
        self,
        connection: socket.socket,
        *,
        max_frame_bytes: int = _DEFAULT_MAX_FRAME_BYTES,
        timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        if not isinstance(connection, socket.socket):
            raise TypeError("connection must be a socket")
        if type(max_frame_bytes) is not int or not 256 <= max_frame_bytes <= 1_048_576:
            raise ValueError("max_frame_bytes must be between 256 and 1048576")
        if (
            type(timeout_seconds) not in (int, float)
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
            or timeout_seconds > 60
        ):
            raise ValueError("timeout_seconds must be finite and in (0, 60]")
        self._connection = connection
        self._max_frame_bytes = max_frame_bytes
        self._timeout_seconds = float(timeout_seconds)
        self._lock = threading.Lock()
        self._closed = False

    def request(self, action_id: str, arguments: Mapping[str, Any]) -> Any:
        """Send one action request and return its JSON result or raise RPCRemoteError."""
        if not isinstance(arguments, Mapping):
            raise RPCProtocolError("arguments must be a JSON object")
        request_id = uuid.uuid4().hex
        request = {
            "request_id": request_id,
            "action_id": action_id,
            "arguments": dict(arguments),
        }
        HostRPCTransport._validate_request(request)
        _validate_json_value(request)
        try:
            payload = json.dumps(
                request,
                separators=(",", ":"),
                ensure_ascii=True,
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise RPCProtocolError("request is not JSON-compatible") from exc

        with self._lock:
            if self._closed:
                raise RPCProtocolError("RPC client is closed")
            self._connection.settimeout(self._timeout_seconds)
            send_frame(
                self._connection,
                payload,
                max_frame_bytes=self._max_frame_bytes,
            )
            response_frame = recv_frame(
                self._connection,
                max_frame_bytes=self._max_frame_bytes,
            )
            if response_frame is None:
                self._closed = True
                raise RPCProtocolError("host closed the RPC connection")
            try:
                response = json.loads(
                    response_frame.decode("utf-8"),
                    object_pairs_hook=_unique_object,
                    parse_constant=_reject_constant,
                )
            except (UnicodeDecodeError, json.JSONDecodeError, RPCProtocolError) as exc:
                self._closed = True
                raise RPCProtocolError("host returned a malformed RPC response") from exc
            return self._validate_response(response, request_id)

    @staticmethod
    def _validate_response(response: Any, request_id: str) -> Any:
        if not isinstance(response, dict) or response.get("request_id") != request_id:
            raise RPCProtocolError("RPC response correlation failed")
        if response.get("ok") is True and set(response) == {"request_id", "ok", "result"}:
            _validate_json_value(response["result"])
            return response["result"]
        if response.get("ok") is False and set(response) == {"request_id", "ok", "error"}:
            error = response["error"]
            if (
                not isinstance(error, dict)
                or set(error) != {"code", "message"}
                or not isinstance(error["code"], str)
                or not isinstance(error["message"], str)
            ):
                raise RPCProtocolError("RPC error response schema is invalid")
            raise RPCRemoteError(error["code"], error["message"])
        raise RPCProtocolError("RPC response schema is invalid")

    def close(self) -> None:
        """Close the workload endpoint; repeated calls are harmless."""
        with self._lock:
            if not self._closed:
                self._closed = True
                self._connection.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
