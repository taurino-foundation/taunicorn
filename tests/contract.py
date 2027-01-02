# SPDX-License-Identifier: MIT OR Apache-2.0
"""Run with an installed wheel; optional arguments: npm consumer directory, Rust peer."""
import asyncio
import inspect
import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

import _taunicorn
import taunicorn

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((ROOT / 'tests/contract.json').read_text())
API = CONTRACT['api']
NODE = ROOT / 'tests'


def verify():
    targets = sorted(CONTRACT['targets'])
    assert len(set(targets)) == len(targets) == 6
    assert sorted(json.loads((ROOT / 'package.json').read_text())['napi']['targets']) == targets
    workflow = (ROOT / '.github/workflows/ci.yml').read_text()
    assert sorted(re.findall(r'(?m)^\s*(?:- )?target: ([\w-]+)$', workflow)) == targets
    for crate in ('rust', 'javascript'):
        build = (ROOT / 'crates' / crate / 'build.rs').read_text()
        assert sorted(re.findall(r'"([\w]+-[\w-]+)"', build)) == targets
    assert set(taunicorn.__all__) == set(API)
    assert {k for k in vars(_taunicorn) if not k.startswith('_')} == set(API)
    assert {k for k in vars(taunicorn) if not k.startswith('_')} == set(API)
    code = (ROOT / 'crates/rust/src/bindings.rs').read_text()
    for name, methods in API.items():
        cls = getattr(taunicorn, name)
        public = {k for k in dir(cls) if not k.startswith('_')}
        assert public == set(methods), (name, public ^ set(methods))
        body = code.split('impl ' + name + ' {', 1)[1].split('\n}', 1)[0]
        found = dict(re.findall(r'pub (?:async )?fn (\w+)\(([^)]*)\)', body))
        assert set(found) == set(methods), (name, found)
        for method in methods:
            asynchronous = method != 'close' and not method.endswith('_sync')
            assert (f'pub async fn {method}(' in body) == asynchronous, (name, method)
        for method, params in methods.items():
            args = list(inspect.signature(getattr(cls, method)).parameters.values())
            assert all(p.default is inspect.Parameter.empty for p in args)
            assert [p.name for p in args if p.name not in ('self', 'cls')] == params, (name, method, args)
            assert re.findall(r'\b(\w+)\s*:', found[method]) == params, (method, found[method])


async def exchange(*client):
    name = 'py-' + uuid.uuid4().hex
    listener = await taunicorn.Server.listen(name, 5000)
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(*client, name, cwd=ROOT)
        peer = await listener.accept(10000)
        try:
            assert await peer.receive(1, 5000) == b'\xff'
            await peer.send(b'\x00', 5000)
            assert await peer.receive(1, 5000) == b'\x01'
        finally:
            await peer.close_async()
        assert await asyncio.wait_for(proc.wait(), 10) == 0
    finally:
        listener.close()
        if proc is not None and proc.returncode is None:
            proc.kill()
            await proc.wait()


async def reverse_exchange(*server, client=None):
    name = 'js-' + uuid.uuid4().hex
    proc = await asyncio.create_subprocess_exec(
        *server, name, stdout=asyncio.subprocess.PIPE,
    )
    try:
        assert (await asyncio.wait_for(proc.stdout.readline(), 10)).strip() == b'ready'
        if client is None:
            await asyncio.to_thread(sync_client, name)
        else:
            await asyncio.to_thread(subprocess.run, [*client, name], timeout=20, check=True)
        assert await asyncio.wait_for(proc.wait(), 10) == 0
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()


def sync_client(name):
    peer = taunicorn.Connection.connect_sync(name, 5000)
    try:
        peer.send_sync(b'\xff', 5000)
        assert peer.receive_sync(1, 5000) == b'\x00'
        peer.send_sync(b'\x01', 5000)
        assert peer.receive_sync(1, 5000) == b''
    finally:
        peer.close()


if __name__ == '__main__':
    verify()
    if len(sys.argv) > 1:
        NODE = Path(sys.argv[1]).resolve(strict=True)
    subprocess.run(['node', NODE / 'contract.cjs'], timeout=15, check=True)
    asyncio.run(exchange('node', NODE / 'contract.cjs'))
    asyncio.run(reverse_exchange('node', NODE / 'peer.mjs'))
    print('contract + Python/Node IPC in both directions: OK')
    if len(sys.argv) > 2:
        rust = Path(sys.argv[2]).resolve(strict=True)
        asyncio.run(exchange(rust, 'client'))
        asyncio.run(reverse_exchange(rust, 'server'))
        print('Python/Rust IPC in both directions: OK')
        asyncio.run(reverse_exchange(rust, 'server', client=['node', NODE / 'contract.cjs']))
        asyncio.run(reverse_exchange('node', NODE / 'peer.mjs', client=[rust, 'client']))
        print('Node/Rust IPC in both directions: OK')
