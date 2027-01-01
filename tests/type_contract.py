# SPDX-License-Identifier: MIT OR Apache-2.0
"""Static test: strict mypy must reject each ignored call or report unused-ignore."""
import _taunicorn
from taunicorn import Connection, Server


def factory_only() -> None:
    Server()  # type: ignore[call-arg]
    Connection()  # type: ignore[call-arg]
    _taunicorn.Server()  # type: ignore[call-arg]
    _taunicorn.Connection()  # type: ignore[call-arg]
    Server(None)  # type: ignore[arg-type]
    Connection(None)  # type: ignore[arg-type]


async def contract(endpoint: str) -> bytes:
    server: Server = await Server.listen(endpoint, 1000)
    peer: Connection = server.accept_sync(1000)
    peer.send_sync(b'x', 1000)
    await peer.send(b'y', 1000)
    chunk: bytes = await peer.receive(1, 1000)
    peer.send_sync('x', 1000)  # type: ignore[arg-type]
    peer.receive_sync(1)  # type: ignore[call-arg]
    server.acceptSync(50)  # type: ignore[attr-defined]
    await peer.close_async()
    server.close()
    return chunk

async def complete(endpoint: str) -> None:
    listener: Server = Server.listen_sync(endpoint, 1000)
    connection: Connection = await Connection.connect(endpoint, 1000)
    remote: Connection = await listener.accept(1000)
    second: Connection = Connection.connect_sync(endpoint, 1000)
    chunk: bytes = remote.receive_sync(32, 1000)
    connection.send_sync(chunk, 500)
    await listener.close_async()
    second.close()
    remote.close()
    connection.close()
