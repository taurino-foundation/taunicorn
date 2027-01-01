# SPDX-License-Identifier: MIT OR Apache-2.0
"""Run once per process: duplex.py sync|async server|client NAME."""

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from taunicorn import Connection, Server

IO_MS = 5000
ACCEPT_MS = 30000


def consume(remaining: bytes, part: bytes) -> bytes:
    if not part:
        raise EOFError("unexpected EOF")
    if not remaining.startswith(part):
        raise ValueError("unexpected message")
    return remaining[len(part) :]


def run_sync(role: str, name: str, expected: bytes) -> None:
    if role == "server":
        with closing(Server.listen_sync(name, IO_MS)) as listener:
            print("ready", flush=True)
            peer = listener.accept_sync(ACCEPT_MS)
    else:
        peer = Connection.connect_sync(name, IO_MS)

    with closing(peer), ThreadPoolExecutor(max_workers=1) as pool:
        writer = pool.submit(peer.send_sync, role.encode(), IO_MS)
        while expected:
            part = peer.receive_sync(min(2, len(expected)), IO_MS)
            expected = consume(expected, part)
        writer.result()
        if role == "client":
            peer.send_sync(b"!", IO_MS)
            if peer.receive_sync(1, IO_MS):
                raise ValueError("expected EOF")


async def receive(peer: Connection, expected: bytes) -> None:
    while expected:
        part = await peer.receive(min(2, len(expected)), IO_MS)
        expected = consume(expected, part)


async def run_async(role: str, name: str, expected: bytes) -> None:
    if role == "server":
        listener = await Server.listen(name, IO_MS)
        try:
            print("ready", flush=True)
            peer = await listener.accept(ACCEPT_MS)
        finally:
            await listener.close_async()
    else:
        peer = await Connection.connect(name, IO_MS)

    try:
        await asyncio.gather(receive(peer, expected), peer.send(role.encode(), IO_MS))
        if role == "client":
            await peer.send(b"!", IO_MS)
            if await peer.receive(1, IO_MS):
                raise ValueError("expected EOF")
    finally:
        await peer.close_async()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("sync", "async"))
    parser.add_argument("role", choices=("server", "client"))
    parser.add_argument("name")
    args = parser.parse_args()
    # The server also waits for the client's acknowledgement before closing.
    message = b"client!" if args.role == "server" else b"server"
    try:
        if args.mode == "sync":
            run_sync(args.role, args.name, message)
        else:
            asyncio.run(run_async(args.role, args.name, message))
    except (RuntimeError, ValueError, EOFError) as exc:
        if str(exc) == "TIMEOUT":
            raise SystemExit(
                f"{args.role}: TIMEOUT (deadline exceeded; not retrying)"
            ) from exc
        raise SystemExit(f"{args.role}: {exc}") from exc
    print("received", message.rstrip(b"!").decode())
