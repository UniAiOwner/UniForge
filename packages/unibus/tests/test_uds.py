"""
Tests for UniBus Unix Domain Socket Transport.
"""

import sys
import json
import asyncio
from contextlib import aclosing
from pathlib import Path
import pytest
from unibus.uds import (
    UDSServer,
    publish_uds_sync,
    is_uds_server_alive,
    subscribe_uds_events,
)


def test_uds_server_lifecycle_and_broadcast(tmp_path: Path):
    async def _async_runner():
        sock_path = tmp_path / "test_unibus.sock"
        server = UDSServer(sock_path)

        # Start server
        await server.start()
        assert sock_path.exists()
        assert is_uds_server_alive(sock_path) is True

        received_events = []

        async def _consume_one():
            async with aclosing(subscribe_uds_events(sock_path)) as events:
                async for pkt in events:
                    received_events.append(pkt)
                    break

        consumer_task = asyncio.create_task(_consume_one())
        await asyncio.sleep(0.05)

        # Broadcast event from server
        test_packet = {"topic": "test.broadcast", "payload": {"val": 42}}
        await server.broadcast(test_packet)

        await asyncio.wait_for(consumer_task, timeout=2.0)
        assert len(received_events) == 1
        assert received_events[0]["topic"] == "test.broadcast"
        assert received_events[0]["payload"]["val"] == 42

        # Test sync publisher to server
        sync_ok = publish_uds_sync({"topic": "client.ping", "data": "hello"}, socket_path=sock_path)
        assert sync_ok is True

        # Stop server
        await server.stop()
        assert not sock_path.exists()
        assert is_uds_server_alive(sock_path) is False

    asyncio.run(_async_runner())
