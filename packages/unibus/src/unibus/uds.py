"""
UniBus High-Speed Unix Domain Socket (UDS) Transport.
Sub-0.1ms Linux kernel IPC with non-blocking fan-out and zero network exposure.
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
import socket
import sys
from pathlib import Path
from typing import Set, Dict, Any, Optional, AsyncGenerator, Tuple

from unibus.config import CANONICAL_SOCKET_PATH, MAX_EVENT_BYTES

logger = logging.getLogger(__name__)


def _is_posix_uds() -> bool:
    return sys.platform != "win32" and hasattr(asyncio, "start_unix_server")


def _read_tcp_endpoint(socket_path: Path) -> Optional[Tuple[str, int]]:
    if not socket_path.exists():
        return None
    try:
        raw = socket_path.read_text(encoding="utf-8").strip()
        host, port_str = raw.rsplit(":", 1)
        return host, int(port_str)
    except Exception:
        return None


def sign_ipc_payload(payload: Dict[str, Any], secret_token: str) -> Dict[str, Any]:
    """Attach HMAC-SHA256 signature to an IPC payload for authenticated TCP loopback transport."""
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sig = hmac.new(secret_token.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return {"payload": payload, "hmac": sig}


def verify_ipc_payload(envelope: Dict[str, Any], secret_token: str) -> Optional[Dict[str, Any]]:
    """Verify HMAC-SHA256 signature on an IPC payload; returns None if tampered or unauthenticated."""
    if not isinstance(envelope, dict) or "payload" not in envelope or "hmac" not in envelope:
        return None
    body = json.dumps(envelope["payload"], sort_keys=True, separators=(",", ":")).encode("utf-8")
    expected = hmac.new(secret_token.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(str(envelope["hmac"]), expected):
        return None
    return envelope["payload"]


class UDSServer:
    """Async Unix Domain Socket Broadcast Server (with 127.0.0.1 loopback fallback on Windows)."""

    def __init__(self, socket_path: Path = CANONICAL_SOCKET_PATH):
        self.socket_path = Path(socket_path)
        self.subscribers: Set[asyncio.StreamWriter] = set()
        self._server: Optional[asyncio.Server] = None
        self._is_running = False

    async def start(self):
        # Clean up stale socket/endpoint file if it exists
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError as exc:
                logger.warning("Failed to unlink stale UDS socket %s: %s", self.socket_path, exc)

        self.socket_path.parent.mkdir(parents=True, exist_ok=True)

        if _is_posix_uds():
            self._server = await asyncio.start_unix_server(
                self._handle_client,
                path=str(self.socket_path)
            )
            # Enforce strict user-only permissions (0600)
            try:
                os.chmod(self.socket_path, 0o600)
            except OSError as exc:
                logger.warning("Failed to chmod UDS socket %s: %s", self.socket_path, exc)
        else:
            self._server = await asyncio.start_server(
                self._handle_client,
                host="127.0.0.1",
                port=0
            )
            port = self._server.sockets[0].getsockname()[1]
            self.socket_path.write_text(f"127.0.0.1:{port}", encoding="utf-8")

        self._is_running = True

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.subscribers.add(writer)
        try:
            while self._is_running:
                line = await reader.readline()
                if not line:
                    break
                if len(line) > MAX_EVENT_BYTES:
                    continue
                # If a client sends an event into the server, broadcast it to all other subscribers
                try:
                    payload = json.loads(line.decode("utf-8"))
                    await self.broadcast(payload)
                except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
                    logger.debug("Dropped malformed UDS client packet: %s", exc)
        except (asyncio.CancelledError, ConnectionResetError, BrokenPipeError) as exc:
            logger.debug("UDS client stream closed: %s", exc)
        finally:
            self.subscribers.discard(writer)
            try:
                writer.close()
                await writer.wait_closed()
            except (OSError, ConnectionError) as exc:
                logger.debug("Ignoring UDS writer close error: %s", exc)

    async def broadcast(self, event_packet: Dict[str, Any]):
        raw_bytes = json.dumps(event_packet).encode("utf-8") + b"\n"
        if len(raw_bytes) > MAX_EVENT_BYTES:
            return
        dead_writers = set()

        for writer in list(self.subscribers):
            try:
                writer.write(raw_bytes)
                await writer.drain()
            except (ConnectionResetError, BrokenPipeError, OSError):
                dead_writers.add(writer)

        for dw in dead_writers:
            self.subscribers.discard(dw)
            try:
                dw.close()
            except (OSError, RuntimeError) as exc:
                logger.debug("Ignoring dead UDS writer close error: %s", exc)

    async def stop(self):
        self._is_running = False
        if self._server:
            self._server.close()
            # Yield so any already-queued accept callbacks register before closing clients
            await asyncio.sleep(0)

        for w in list(self.subscribers):
            try:
                w.close()
                await w.wait_closed()
            except (OSError, ConnectionError, RuntimeError) as exc:
                logger.debug("Ignoring UDS subscriber close error during stop: %s", exc)
        self.subscribers.clear()

        if self._server:
            if hasattr(self._server, "close_clients"):
                self._server.close_clients()
            await self._server.wait_closed()
            self._server = None

        # Yield twice so transport connection_lost/detach callbacks finish before loop exit
        await asyncio.sleep(0)
        await asyncio.sleep(0)

        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError as exc:
                logger.warning("Failed to unlink UDS socket %s on stop: %s", self.socket_path, exc)


def _connect_sync_socket(socket_path: Path, timeout: float) -> Optional[socket.socket]:
    if not socket_path.exists():
        return None
    if _is_posix_uds():
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        sock.connect(str(socket_path))
        return sock
    endpoint = _read_tcp_endpoint(socket_path)
    if not endpoint:
        return None
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    sock.connect(endpoint)
    return sock


def is_uds_server_alive(socket_path: Path = CANONICAL_SOCKET_PATH) -> bool:
    """Checks if the UDS socket (or Windows loopback endpoint) accepts connections."""
    try:
        sock = _connect_sync_socket(socket_path, timeout=0.2)
        if sock is None:
            return False
        sock.close()
        return True
    except (ConnectionRefusedError, socket.timeout, OSError):
        return False


def publish_uds_sync(event_packet: Dict[str, Any], socket_path: Path = CANONICAL_SOCKET_PATH) -> bool:
    """Synchronous fast-path publisher to the UDS daemon."""
    raw_bytes = (json.dumps(event_packet) + "\n").encode("utf-8")
    if len(raw_bytes) > MAX_EVENT_BYTES:
        return False
    try:
        sock = _connect_sync_socket(socket_path, timeout=0.5)
        if sock is None:
            return False
        sock.sendall(raw_bytes)
        sock.close()
        return True
    except (ConnectionRefusedError, socket.timeout, OSError):
        return False


async def subscribe_uds_events(socket_path: Path = CANONICAL_SOCKET_PATH) -> AsyncGenerator[Dict[str, Any], None]:
    """Async generator streaming events from the UDS server."""
    if _is_posix_uds():
        reader, writer = await asyncio.open_unix_connection(str(socket_path))
    else:
        endpoint = _read_tcp_endpoint(socket_path)
        if not endpoint:
            raise ConnectionError(f"UDS loopback endpoint not found: {socket_path}")
        reader, writer = await asyncio.open_connection(endpoint[0], endpoint[1])

    try:
        while True:
            line = await reader.readline()
            if not line:
                break
            if len(line) > MAX_EVENT_BYTES:
                continue
            try:
                packet = json.loads(line.decode("utf-8"))
                yield packet
            except json.JSONDecodeError:
                continue
    finally:
        writer.close()
        await writer.wait_closed()
