"""
UniBus High-Speed Unix Domain Socket (UDS) Transport.
Sub-0.1ms Linux kernel IPC with non-blocking fan-out and zero network exposure.
"""

import asyncio
import errno
import gc
import hashlib
import hmac
import json
import logging
import os
import socket
import sys
from pathlib import Path
from typing import Set, Dict, Any, Optional, AsyncGenerator, Tuple, List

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
    except (OSError, ValueError) as exc:
        logger.debug("Failed to read TCP loopback endpoint from %s: %s", socket_path, exc)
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

    BROADCAST_DRAIN_TIMEOUT = 0.1

    def __init__(self, socket_path: Path = CANONICAL_SOCKET_PATH, secret_token: Optional[str] = None):
        self.socket_path = Path(socket_path)
        self.secret_token: Optional[str] = (
            secret_token if secret_token is not None else os.environ.get("UNIBUS_IPC_SECRET")
        )
        self.subscribers: Set[asyncio.StreamWriter] = set()
        self._client_tasks: Set[asyncio.Task[Any]] = set()
        self._server: Optional[asyncio.Server] = None
        self._is_running = False

    async def start(self):
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)

        # Safely clean up dangling symlinks or stale sockets without unlinking an active server
        if os.path.lexists(self.socket_path):
            if self.socket_path.is_symlink() and not self.socket_path.exists():
                try:
                    self.socket_path.unlink()
                except OSError as exc:
                    logger.warning("Failed to unlink dangling symlink %s: %s", self.socket_path, exc)
            else:
                if is_uds_server_alive(self.socket_path):
                    raise OSError(errno.EADDRINUSE, f"UDS socket already active: {self.socket_path}")
                try:
                    self.socket_path.unlink()
                except OSError as exc:
                    logger.warning("Failed to unlink stale UDS socket %s: %s", self.socket_path, exc)

        if _is_posix_uds():
            srv_sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                old_umask = os.umask(0o177)
                try:
                    srv_sock.bind(str(self.socket_path))
                finally:
                    os.umask(old_umask)
                srv_sock.listen(128)
                srv_sock.setblocking(False)
                self._server = await asyncio.start_unix_server(
                    self._handle_client,
                    sock=srv_sock,
                    limit=MAX_EVENT_BYTES,
                )
            except BaseException:
                srv_sock.close()
                raise
        else:
            self._server = await asyncio.start_server(
                self._handle_client,
                host="127.0.0.1",
                port=0,
                limit=MAX_EVENT_BYTES,
            )
            port = self._server.sockets[0].getsockname()[1]
            self.socket_path.write_text(f"127.0.0.1:{port}", encoding="utf-8")

        self._is_running = True

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        task = asyncio.current_task()
        if task is not None:
            self._client_tasks.add(task)
        self.subscribers.add(writer)
        try:
            while self._is_running:
                try:
                    line = await reader.readline()
                except (asyncio.LimitOverrunError, ValueError) as exc:
                    logger.warning("UDS client exceeded MAX_EVENT_BYTES (%d): %s", MAX_EVENT_BYTES, exc)
                    break
                if not line:
                    break
                if len(line) > MAX_EVENT_BYTES:
                    continue
                # If a client sends an event into the server, broadcast it to all other subscribers
                try:
                    raw_packet = json.loads(line.decode("utf-8"))
                    if self.secret_token:
                        payload = verify_ipc_payload(raw_packet, self.secret_token)
                        if payload is None:
                            logger.warning("Rejected unauthenticated/tampered UDS packet")
                            continue
                    else:
                        payload = raw_packet
                    await self.broadcast(payload)
                except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
                    logger.debug("Dropped malformed UDS client packet: %s", exc)
        except (asyncio.CancelledError, ConnectionResetError, BrokenPipeError) as exc:
            logger.debug("UDS client stream closed: %s", exc)
        finally:
            if task is not None:
                self._client_tasks.discard(task)
            self.subscribers.discard(writer)
            try:
                writer.close()
                await writer.wait_closed()
            except (OSError, ConnectionError) as exc:
                logger.debug("Ignoring UDS writer close error: %s", exc)

    async def broadcast(self, event_packet: Dict[str, Any]):
        wire_packet = sign_ipc_payload(event_packet, self.secret_token) if self.secret_token else event_packet
        raw_bytes = json.dumps(wire_packet).encode("utf-8") + b"\n"
        if len(raw_bytes) > MAX_EVENT_BYTES:
            return
        writers = list(self.subscribers)
        if not writers:
            return

        dead_writers: Set[asyncio.StreamWriter] = set()
        active_writers: List[asyncio.StreamWriter] = []

        for writer in writers:
            if writer.is_closing():
                dead_writers.add(writer)
                continue
            try:
                writer.write(raw_bytes)
                active_writers.append(writer)
            except (ConnectionResetError, BrokenPipeError, OSError, RuntimeError):
                dead_writers.add(writer)

        if active_writers:
            async def _drain_one(w: asyncio.StreamWriter) -> Optional[asyncio.StreamWriter]:
                try:
                    await asyncio.wait_for(w.drain(), timeout=self.BROADCAST_DRAIN_TIMEOUT)
                    return None
                except (asyncio.TimeoutError, ConnectionResetError, BrokenPipeError, OSError, RuntimeError) as exc:
                    logger.debug("Evicting slow/dead UDS subscriber during broadcast: %s", exc)
                    return w

            results = await asyncio.gather(*(_drain_one(w) for w in active_writers))
            for failed in results:
                if failed is not None:
                    dead_writers.add(failed)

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
            # Yield so any in-flight _accept_connection2 tasks finish creating transports
            # before we close clients and wait_closed().
            await asyncio.sleep(0.01)

        for w in list(self.subscribers):
            try:
                w.close()
                await w.wait_closed()
            except (OSError, ConnectionError, RuntimeError) as exc:
                logger.debug("Ignoring UDS subscriber close error during stop: %s", exc)
        self.subscribers.clear()

        if self._server:
            await asyncio.sleep(0.01)
            if hasattr(self._server, "close_clients"):
                self._server.close_clients()
            for ctask in list(self._client_tasks):
                if not ctask.done():
                    ctask.cancel()
            if self._client_tasks:
                await asyncio.gather(*list(self._client_tasks), return_exceptions=True)
                self._client_tasks.clear()
            await asyncio.sleep(0.01)
            if hasattr(self._server, "abort_clients"):
                self._server.abort_clients()
            await asyncio.sleep(0)
            await self._server.wait_closed()
            self._server = None

        gc.collect()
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
        try:
            sock.settimeout(timeout)
            sock.connect(str(socket_path))
            return sock
        except BaseException:
            sock.close()
            raise
    endpoint = _read_tcp_endpoint(socket_path)
    if not endpoint:
        return None
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect(endpoint)
        return sock
    except BaseException:
        sock.close()
        raise


def is_uds_server_alive(socket_path: Path = CANONICAL_SOCKET_PATH) -> bool:
    """Checks if the UDS socket (or Windows loopback endpoint) accepts connections."""
    try:
        sock = _connect_sync_socket(socket_path, timeout=0.2)
        if sock is None:
            return False
        with sock:
            return True
    except (ConnectionRefusedError, socket.timeout, OSError) as exc:
        logger.debug("UDS liveness probe failed for %s: %s", socket_path, exc)
        return False


def publish_uds_sync(
    event_packet: Dict[str, Any],
    socket_path: Path = CANONICAL_SOCKET_PATH,
    secret_token: Optional[str] = None,
) -> bool:
    """Synchronous fast-path publisher to the UDS daemon."""
    resolved_secret = secret_token if secret_token is not None else os.environ.get("UNIBUS_IPC_SECRET")
    wire_packet = sign_ipc_payload(event_packet, resolved_secret) if resolved_secret else event_packet
    raw_bytes = (json.dumps(wire_packet) + "\n").encode("utf-8")
    if len(raw_bytes) > MAX_EVENT_BYTES:
        return False
    try:
        sock = _connect_sync_socket(socket_path, timeout=0.5)
        if sock is None:
            return False
        with sock:
            sock.sendall(raw_bytes)
        return True
    except (ConnectionRefusedError, socket.timeout, OSError) as exc:
        logger.debug("UDS sync publish failed for %s: %s", socket_path, exc)
        return False


async def subscribe_uds_events(
    socket_path: Path = CANONICAL_SOCKET_PATH,
    secret_token: Optional[str] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """Async generator streaming events from the UDS server."""
    resolved_secret = secret_token if secret_token is not None else os.environ.get("UNIBUS_IPC_SECRET")
    if _is_posix_uds():
        reader, writer = await asyncio.open_unix_connection(
            str(socket_path),
            limit=MAX_EVENT_BYTES,
        )
    else:
        endpoint = _read_tcp_endpoint(socket_path)
        if not endpoint:
            raise ConnectionError(f"UDS loopback endpoint not found: {socket_path}")
        reader, writer = await asyncio.open_connection(
            endpoint[0],
            endpoint[1],
            limit=MAX_EVENT_BYTES,
        )

    try:
        while True:
            try:
                line = await reader.readline()
            except (asyncio.LimitOverrunError, ValueError) as exc:
                logger.warning("UDS subscriber stream exceeded MAX_EVENT_BYTES (%d): %s", MAX_EVENT_BYTES, exc)
                break
            if not line:
                break
            if len(line) > MAX_EVENT_BYTES:
                continue
            try:
                raw_packet = json.loads(line.decode("utf-8"))
                if resolved_secret:
                    packet = verify_ipc_payload(raw_packet, resolved_secret)
                    if packet is None:
                        logger.warning("Dropped tampered UDS broadcast packet")
                        continue
                else:
                    packet = raw_packet
                yield packet
            except json.JSONDecodeError as exc:
                logger.debug("Dropped malformed UDS broadcast packet: %s", exc)
                continue
    finally:
        writer.close()
        await writer.wait_closed()
