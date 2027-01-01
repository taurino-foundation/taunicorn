# SPDX-License-Identifier: MIT OR Apache-2.0
"""Installed abi3 wheel on old interpreters, no pytest or project imports."""
import asyncio
import uuid
from contextlib import ExitStack, closing

from taunicorn import Connection, Server


def verify(value, expected):
    if value != expected:
        raise RuntimeError('invalid IPC response')


def sync():
    name = 'sync-' + uuid.uuid4().hex
    with ExitStack() as stack:
        server = stack.enter_context(closing(Server.listen_sync(name, 5000)))
        client = stack.enter_context(closing(Connection.connect_sync(name, 5000)))
        peer = stack.enter_context(closing(server.accept_sync(5000)))
        client.send_sync(b'X', 5000)
        verify(peer.receive_sync(1, 5000), b'X')
        peer.send_sync(b'Y', 5000)
        verify(client.receive_sync(1, 5000), b'Y')


async def asynchronous():
    name = 'async-' + uuid.uuid4().hex
    with ExitStack() as stack:
        server = stack.enter_context(closing(await Server.listen(name, 5000)))
        client = stack.enter_context(closing(await Connection.connect(name, 5000)))
        peer = stack.enter_context(closing(await server.accept(5000)))
        await client.send(b'A', 5000)
        verify(await peer.receive(1, 5000), b'A')
        await peer.send(b'B', 5000)
        verify(await client.receive(1, 5000), b'B')
        await peer.close_async()


if __name__ == '__main__':
    sync()
    asyncio.run(asynchronous())
    print('installed wheel: sync + async OK')
