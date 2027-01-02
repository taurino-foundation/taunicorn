import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pytest
import taunicorn as ipc

T = 5000


@pytest.fixture
def endpoint(monkeypatch):
    name = f"py-{uuid4().hex}"
    if os.name == "nt":
        yield name
        return

    # The private transport rejects world-writable ancestors, including /tmp.
    old_mask = os.umask(0o077)
    try:
        parent = os.environ.get("XDG_RUNTIME_DIR") or Path.home()
        with TemporaryDirectory(dir=parent) as runtime:
            monkeypatch.setenv("XDG_RUNTIME_DIR", runtime)
            yield name
    finally:
        os.umask(old_mask)


def test_sync_roundtrip_and_eof(endpoint):
    server = ipc.Server.listen_sync(endpoint=endpoint, timeout_ms=T)
    client = ipc.Connection.connect_sync(endpoint=endpoint, timeout_ms=T)
    peer = server.accept_sync(timeout_ms=T)
    server.close()
    try:
        assert client.send_sync(data=b"\xff", timeout_ms=T) is None
        assert peer.receive_sync(max_bytes=65536, timeout_ms=T) == b"\xff"
        peer.send_sync(b"\0", T)
        assert client.receive_sync(1, T) == b"\0"
        peer.close()
        assert client.receive_sync(1, T) == b""
    finally:
        peer.close()
        client.close()


async def test_async_roundtrip_and_eof(endpoint):
    server = await ipc.Server.listen(endpoint=endpoint, timeout_ms=T)
    peer, client = await asyncio.gather(
        server.accept(timeout_ms=T),
        ipc.Connection.connect(endpoint=endpoint, timeout_ms=T),
    )
    assert await server.close_async() is None
    try:
        assert await client.send(data=b"\xff", timeout_ms=T) is None
        assert await peer.receive(max_bytes=65536, timeout_ms=T) == b"\xff"
        await peer.send(b"\0", T)
        assert await client.receive(1, T) == b"\0"
        assert await peer.close_async() is None
        assert await client.receive(1, T) == b""
    finally:
        await peer.close_async()
        await client.close_async()


async def test_deadlines_and_close_cancel_pending_io(endpoint):
    server = await ipc.Server.listen(endpoint, T)
    with pytest.raises(RuntimeError, match="^TIMEOUT$"):
        await server.accept(10)
    client = ipc.Connection.connect_sync(endpoint, T)
    peer = await server.accept(T)
    try:
        with pytest.raises(RuntimeError, match="^TIMEOUT$"):
            client.receive_sync(1, 10)
        pending = [server.accept(T), peer.receive(1, T), peer.receive(1, T)]
        await asyncio.sleep(0)
        server.close()
        await peer.close_async()
        for op in pending:
            with pytest.raises(RuntimeError, match="^CLOSED$"):
                await asyncio.wait_for(op, 2)
        with pytest.raises(RuntimeError, match="^CLOSED$"):
            peer.send_sync(b"", T)
        with pytest.raises(RuntimeError, match="^INVALID_ARGUMENT$"):
            server.accept_sync(0)
        with pytest.raises(RuntimeError, match="^INVALID_ARGUMENT$"):
            peer.send_sync(b"", 0)
        with pytest.raises(RuntimeError, match="^INVALID_ARGUMENT$"):
            peer.receive_sync(1, 0)
    finally:
        server.close()
        peer.close()
        client.close()


async def test_python_cancel_does_not_consume_next_read(endpoint):
    server = ipc.Server.listen_sync(endpoint, T)
    client = await ipc.Connection.connect(endpoint, T)
    peer = server.accept_sync(T)
    server.close()
    try:
        read = asyncio.ensure_future(peer.receive(1, T))
        read.cancel()
        with pytest.raises(asyncio.CancelledError):
            await read
        # Allow asyncio to deliver the cancellation before sending any data.
        with pytest.raises(RuntimeError, match="^TIMEOUT$"):
            await peer.receive(1, 20)
        await client.send(b"x", T)
        assert await peer.receive(1, T) == b"x"
    finally:
        client.close()
        peer.close()


async def test_arguments_and_bounds(endpoint):
    invalid = "^INVALID_ARGUMENT$"
    for value in (False, True, 0, -1, 2**31, 2**80, 1.0, "1", None):
        with pytest.raises(RuntimeError, match=invalid):
            ipc.Server.listen_sync(endpoint, value)
        with pytest.raises(RuntimeError, match=invalid):
            await ipc.Connection.connect(endpoint, value)
    for name in ("", "../bad", b"bad", None):
        with pytest.raises(RuntimeError, match=invalid):
            await ipc.Server.listen(name, T)
        with pytest.raises(RuntimeError, match=invalid):
            ipc.Connection.connect_sync(name, T)
    server = ipc.Server.listen_sync(endpoint, 2**31 - 1)
    client = await ipc.Connection.connect(endpoint, T)
    peer = await server.accept(T)
    try:
        with pytest.raises(RuntimeError, match=invalid):
            server.accept_sync(True)
        with pytest.raises(RuntimeError, match=invalid):
            await server.accept(0)
        for n in (False, True, -1, 0, 0.1, 65537, 2**80):
            with pytest.raises(RuntimeError, match=invalid):
                await peer.receive(n, T)
            with pytest.raises(RuntimeError, match=invalid):
                peer.receive_sync(n, T)
        for data in ("x", [1], bytearray(1), memoryview(b"x"), bytes(16 * 1024**2 + 1)):
            with pytest.raises(RuntimeError, match=invalid):
                await client.send(data, T)
            with pytest.raises(RuntimeError, match=invalid):
                client.send_sync(data, T)
        for method, arg in ((client.send, b""), (peer.receive, 1)):
            with pytest.raises(RuntimeError, match=invalid):
                await method(arg, 0)
    finally:
        server.close()
        client.close()
        peer.close()


async def test_mixed_api_survives_listener_close_and_reports_sticky_eof(endpoint):
    listener = ipc.Server.listen_sync(endpoint, T)
    client = await ipc.Connection.connect(endpoint, T)
    peer = listener.accept_sync(T)
    listener.close()
    try:
        await client.send(b"abc", T)
        assert peer.receive_sync(1, T) == b"a"
        assert await peer.receive(1, T) == b"b"
        assert peer.receive_sync(1, T) == b"c"
        await client.close_async()
        assert await peer.receive(1, T) == b""
        assert peer.receive_sync(1, T) == b""
    finally:
        peer.close()
        client.close()
