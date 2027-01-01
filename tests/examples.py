# SPDX-License-Identifier: MIT OR Apache-2.0
"""Exercise the public examples in separate processes, including mixed languages."""

from __future__ import annotations

import argparse
import asyncio
import itertools
import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ("rust", "python", "javascript", "typescript")


def commands(languages: Sequence[str], rust_binary: Path | None, prebuilt_ts: bool) -> dict[str, list[str]]:
    programs = {}
    if "rust" in languages and rust_binary is not None:
        programs["rust"] = [str(rust_binary.resolve(strict=True))]
    elif "rust" in languages:
        target = ROOT / os.environ.get("CARGO_TARGET_DIR", "target/examples-rust")
        subprocess.run(
            [
                "cargo",
                "build",
                "--locked",
                "--manifest-path",
                "examples/rust/Cargo.toml",
                "--target-dir",
                target,
            ],
            cwd=ROOT,
            timeout=600,
            check=True,
        )
        binary = "taunicorn-example.exe" if os.name == "nt" else "taunicorn-example"
        programs["rust"] = [str(target / "debug" / binary)]
    if "python" in languages:
        programs["python"] = [sys.executable, "-I", "examples/python/duplex.py"]
    if "javascript" in languages:
        programs["javascript"] = ["node", "examples/javascript/duplex.mjs"]
    peers = {
        f"{name}-{mode}": [*cmd, mode]
        for name, cmd in programs.items()
        for mode in ("sync", "async")
    }
    if "typescript" in languages:
        if not prebuilt_ts:
            subprocess.run(
                [
                    "node",
                    ".yarn/releases/yarn-4.18.1.cjs",
                    "tsc",
                    "-p",
                    "examples/typescript",
                ],
                cwd=ROOT,
                timeout=120,
                check=True,
            )
        peers["typescript-sync"] = ["node", "examples/typescript/dist/sync.cjs"]
        peers["typescript-async"] = ["node", "examples/typescript/dist/async.mjs"]
    return peers


@asynccontextmanager
async def peer(
    cmd: list[str], role: str, name: str
) -> AsyncIterator[asyncio.subprocess.Process]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        role,
        name,
        cwd=ROOT,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        yield proc
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await asyncio.wait_for(proc.wait(), 5)


async def expect(
    proc: asyncio.subprocess.Process, output: bytes, status: int = 0
) -> None:
    stdout, _ = await asyncio.wait_for(proc.communicate(), 15)
    if proc.returncode != status or output not in stdout.splitlines():
        raise AssertionError(
            f"exit {proc.returncode}: {stdout!r}; expected {status}: {output!r}"
        )


async def deadline_case(cmd: list[str]) -> None:
    async with peer(cmd, "server", "ex-" + uuid.uuid4().hex[:16]) as server:
        stdout, _ = await asyncio.wait_for(server.communicate(), 50)
        lines = stdout.splitlines()
        if server.returncode != 1 or lines != [b"ready", b"server: TIMEOUT (deadline exceeded; not retrying)"]:
            raise AssertionError(f"unexpected accept deadline result: {stdout!r}")


async def exercise(peers: dict[str, list[str]], timeouts: bool) -> None:
    if timeouts:
        await asyncio.gather(*(deadline_case(cmd) for cmd in peers.values()))
        print(f"OK: {len(peers)} accept deadlines", flush=True)
    for label, cmd in peers.items():
        print(f"invalid endpoint: {label}", flush=True)
        async with peer(cmd, "client", "../bad") as client:
            await expect(client, b"client: INVALID_ARGUMENT", 1)

    for left, right in itertools.product(peers, repeat=2):
        print(f"server={left} client={right}", flush=True)
        name = "ex-" + uuid.uuid4().hex[:16]
        async with peer(peers[left], "server", name) as server:
            assert server.stdout is not None
            line = await asyncio.wait_for(server.stdout.readline(), 15)
            if line.strip() != b"ready":
                raise AssertionError(f"server not ready: {line!r}")
            async with peer(peers[right], "client", name) as client:
                await expect(client, b"received server")
                await expect(server, b"received client")
    print(f"OK: {len(peers) ** 2} pairs, {len(peers)} rejected endpoints")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", choices=LANGUAGES, default=LANGUAGES)
    parser.add_argument("--prebuilt-rust", type=Path, help="use a separately built target binary")
    parser.add_argument("--prebuilt-ts", action="store_true", help="use previously compiled ESM and CJS examples")
    parser.add_argument("--timeouts", action="store_true", help="also wait for real accept timeouts")
    args = parser.parse_args()
    asyncio.run(exercise(commands(args.only, args.prebuilt_rust, args.prebuilt_ts), args.timeouts))
