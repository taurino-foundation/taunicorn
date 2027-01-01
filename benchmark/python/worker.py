# SPDX-License-Identifier: MIT OR Apache-2.0
"""One PyO3 peer; launched by benchmark/run.py."""

import asyncio
import json
import os
import sys
from time import perf_counter_ns as now

from taunicorn import Connection, Server

MS = 5000


def gate(label: str) -> None:
    print(label, os.getpid(), flush=True)
    if sys.stdin.buffer.read(1) != b"!":
        raise RuntimeError("benchmark controller disconnected")


async def main() -> None:
    mode, role, name, *params = sys.argv[1:]
    size, warmup, count = map(int, params)
    asynchronous = mode == "async"
    server = role == "server"
    suffix = (bytes(range(256)) * ((size + 255) // 256))[4:size]
    result: dict[str, list[int]] = {} if server else {"round_trip": [], "send": [], "receive": []}
    listener = None
    try:
        if server:
            start = now()
            listener = (
                await Server.listen(name, MS) if asynchronous else Server.listen_sync(name, MS)
            )
            result["listen"] = [now() - start]
        gate("ready")
        start = now()
        if listener is not None:
            peer = await listener.accept(MS) if asynchronous else listener.accept_sync(MS)
        else:
            peer = (
                await Connection.connect(name, MS)
                if asynchronous
                else Connection.connect_sync(name, MS)
            )
        result["accept" if server else "connect"] = [now() - start]
        try:
            for i in range(warmup + count):
                if i == warmup:
                    batch = now()
                data = i.to_bytes(4, "little") + suffix
                if not server:
                    start = now()
                    if asynchronous:
                        await peer.send(data, MS)
                    else:
                        peer.send_sync(data, MS)
                    sent = now()
                chunks = []
                left = size
                while left:
                    limit = min(left, 65536)
                    part = (
                        await peer.receive(limit, MS)
                        if asynchronous
                        else peer.receive_sync(limit, MS)
                    )
                    if not part:
                        raise EOFError("unexpected EOF")
                    chunks.append(part)
                    left -= len(part)
                frame = b"".join(chunks)
                end = now()
                if frame != data:
                    raise ValueError(f"corrupt frame {i}")
                if server:
                    if asynchronous:
                        await peer.send(frame, MS)
                    else:
                        peer.send_sync(frame, MS)
                elif i >= warmup:
                    result["send"].append(sent - start)
                    result["receive"].append(end - sent)
                    result["round_trip"].append(end - start)
            if not server:
                elapsed = now() - batch
            gate("exchanged")
        finally:
            start = now()
            if asynchronous:
                await peer.close_async()
            else:
                peer.close()
            result["close_peer" if server else "close_client"] = [now() - start]
    finally:
        if listener is not None:
            start = now()
            if asynchronous:
                await listener.close_async()
            else:
                listener.close()
            result["close_server"] = [now() - start]
    print(json.dumps(result if server else {**result, "elapsed_ns": elapsed}))


if __name__ == "__main__":
    asyncio.run(main())