# SPDX-License-Identifier: MIT OR Apache-2.0
"""Check the built distributions, not the staging directories."""
import platform
import re
import sys
import tarfile
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dist = Path(sys.argv[1])
(wheel,) = dist.glob('*.whl')
(source,) = dist.glob('*.tar.gz')
(node,) = dist.glob('*.tgz')
(crate,) = dist.glob('*.crate')


def contents(archive, name):
    member, = [m for m in archive if m.isfile() and m.name.partition('/')[2] == name]
    return archive.extractfile(member).read()


with zipfile.ZipFile(wheel) as whl, tarfile.open(source) as sdist, tarfile.open(node) as npm, tarfile.open(crate) as rs:
    for name in ('__init__.py', '__init__.pyi', '_taunicorn.pyi', 'py.typed'):
        path = 'bindings/python/' + name
        expected = (root / path).read_bytes()
        assert bool(expected) == (name != 'py.typed'), path
        installed = name if name == '_taunicorn.pyi' else 'taunicorn/' + name
        assert whl.read(installed) == contents(sdist, path) == expected, path
    assert whl.read('_taunicorn-stubs/__init__.pyi') == whl.read('_taunicorn.pyi')
    for name in ('index.cjs', 'index.js', 'index.d.cts', 'index.d.ts'):
        path = 'bindings/javascript/' + name
        assert contents(npm, path) == (root / path).read_bytes(), path
    system = 'freebsd' if re.fullmatch(r'freebsd[0-9]+', sys.platform) else sys.platform
    host = (system, platform.machine().lower())
    abi = {
        ('win32', 'arm64'): 'win32-arm64-msvc',
        ('darwin', 'x86_64'): 'darwin-x64',
        ('win32', 'amd64'): 'win32-x64-msvc',
        ('linux', 'x86_64'): 'linux-x64-gnu',
        ('darwin', 'arm64'): 'darwin-arm64',
        ('freebsd', 'amd64'): 'freebsd-x64',
    }.get(host)
    assert abi, 'unsupported package host'
    addon = f'bindings/javascript/taunicorn.{abi}.node'
    modules = [m.name for m in npm if m.name.endswith('.node')]
    assert modules == ['package/' + addon], 'unexpected native modules'
    assert contents(npm, addon) == (root / addon).read_bytes(), addon
    for name in ('LICENSE-MIT', 'LICENSE-APACHE'):
        path = 'LICENSE/' + name
        expected = (root / path).read_bytes()
        assert contents(rs, name) == contents(npm, path) == contents(sdist, path) == expected, name
        license_path, = [p for p in whl.namelist() if p.endswith('/licenses/' + path)]
        assert whl.read(license_path) == expected, name
print('crate, sdist, wheel and npm: package files OK')
