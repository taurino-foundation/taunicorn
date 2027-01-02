# SPDX-License-Identifier: MIT OR Apache-2.0
"""Read-only inspection of a single Taunicorn host build (Python 3.11+)."""
import argparse
import base64
import csv
import gzip
import io
import json
import os
import platform
import re
import stat
import sys
import tarfile
import zipfile
from email.parser import BytesHeaderParser
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote

import tomllib

ROOT = Path(__file__).resolve().parents[1]
LICENSE = 'MIT OR Apache-2.0'
LIMIT = 128 * 1024 * 1024
# Source directory key -> Cargo package name.
CRATES = {'rust': 'taunicorn', 'python': 'python', 'javascript': 'javascript'}
KINDS = {'crate': '.crate', 'sdist': '.tar.gz', 'wheel': '.whl', 'npm': '.tgz'}


class Invalid(Exception):
    """Only fixed issue codes may leave the scanner."""


def require(condition, code):
    if not condition:
        raise Invalid(code)


def toml(data):
    return tomllib.loads(data.decode('utf-8'))


def source():
    inputs = [Path(p) for p in ('Cargo.toml', 'pyproject.toml', 'package.json',
                                'rust-toolchain.toml', '.cargo/config.toml')]
    for folder in ('crates', 'bindings'):
        inputs.extend(p.relative_to(ROOT) for p in (ROOT / folder).rglob('*')
                      if p.suffix in {'.rs', '.toml', '.py', '.pyi', '.typed', '.js', '.cjs', '.ts', '.cts'}
                      and 'target' not in p.relative_to(ROOT).parts and p.is_file())
    digest = sha256()
    for path in sorted(inputs, key=Path.as_posix):
        digest.update(path.as_posix().encode() + b'\0' + sha256((ROOT / path).read_bytes()).digest())
    locks = {name: sha256((ROOT / name).read_bytes()).hexdigest()
             for name in ('Cargo.lock', 'uv.lock', 'yarn.lock')}
    return {'sha256': digest.hexdigest(), 'locks': locks}


def unpack(data, wheel):
    files = {}
    seen = set()
    total = 0

    def check(name, size):
        nonlocal total
        total += size
        key = name.removesuffix('/').casefold()
        require(key not in seen, 'duplicate-member')
        require(len(seen) < 4096 and 0 <= size <= total <= LIMIT, 'archive-limit')
        require('\\' not in key and ':' not in key and '\0' not in key
                and not {'', '.', '..'}.intersection(key.split('/')), 'unsafe-member')
        seen.add(key)

    if wheel:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for item in archive.infolist():
                check(item.orig_filename, item.file_size)
                mode = stat.S_IFMT(item.external_attr >> 16)
                require(mode in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG), 'unsafe-member')
                if not item.is_dir():
                    files[item.filename] = archive.read(item)
    else:
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            raw = stream.read(LIMIT + 1)
        require(len(raw) <= LIMIT, 'archive-limit')
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
            for item in archive:
                check(item.name, item.size)
                require(item.isdir() or item.isfile(), 'unsafe-member')
                if item.isfile():
                    files[item.name] = archive.extractfile(item).read()
    return files


def python_metadata(data):
    headers = BytesHeaderParser().parsebytes(data)
    fields = {'name': 'Name', 'version': 'Version', 'license': 'License-Expression',
              'python': 'Requires-Python'}
    require(not headers.defects and all(len(headers.get_all(k, [])) == 1 for k in fields.values()),
            'python-metadata')
    return {key: headers[value] for key, value in fields.items()}


def parse_json(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), 'duplicate-json-key')
        return obj

    return json.loads(data, object_pairs_hook=unique)


# Catch both ordinary and NUL-interleaved (UTF-16) markers without printing matches.
DRIVE = rb'[a-z]:[\\/](?!/)|\\\\[^\\/\s]+\\|file:[\\/]'
BUILD = rb'/(?:home|users|root|tmp|private|var|mnt|opt|builds?|runner|work|workspace|__w|github|usr/local)/'


def local_binary(data):
    # Distinguish filesystem roots from Win32 pipe prefixes and random machine code.
    # A UNC share need not have a child. Exclude the three-slash pipe literal,
    # not shares named pipe. Rust can concatenate a diagnostic and a remapped path.
    # A non-NUL control byte cannot start a Win32 path component. Keep
    # detecting an isolated, NUL-terminated drive root and real file names.
    # Check UTF-16LE roots before stripping NULs. Only reject a control or
    # separator at the start of a share when its high byte is also zero.
    if b'\\\x00\\\x00' in data:
        wide_unc = (rb'(?<!\\\x00)(?:\\\x00){2}(?:\?\x00\\\x00U\x00N\x00C\x00\\\x00)?'
                    rb'[a-z0-9_]\x00(?:[a-z0-9_.-]\x00)*+\\\x00(?![\x00-\x1f\\/]\x00)..')
        if re.search(wide_unc, data, re.IGNORECASE | re.DOTALL):
            return True

    pattern = (rb'[a-z]\x00:\x00[\\/]\x00(?!/\x00)|'
               rb'[a-z]:[\\/](?![/\x01-\x1f])|file:[\\/]|'
               rb'(?<!\\)\\\\(?:\?\\UNC\\)?[a-z0-9_][a-z0-9_.-]*\\[^\x00-\x1f\\/]'
               + b'|' + BUILD)
    return any(re.search(pattern, value.replace(b'Caused by:/_', b'/_'), re.IGNORECASE)
               for value in (data, data.replace(b'\0', b'')))


def wheel_sbom(files, version, locked, blockers):
    names = [name for name in files if '/sboms/' in name]
    if not names:
        blockers.append('missing-sbom')
        return None
    require(names == [f'taunicorn-{version}.dist-info/sboms/python.cyclonedx.json'], 'wheel-sbom')
    data = files[names[0]]
    bom = parse_json(data)
    root = bom['metadata']['component']
    require(bom['bomFormat'] == 'CycloneDX' and bom['specVersion'] == '1.5'
            and root['name'] == 'python' and root['version'] == version, 'wheel-sbom')
    seen = set()
    for component in bom['components']:
        key = component['name'], component['version']
        require(key in locked and key not in seen, 'wheel-sbom')
        seen.add(key)
        checksum = locked[key][1]
        if checksum:
            hashes = [h['content'] for h in component.get('hashes', []) if h['alg'] == 'SHA-256']
            require(hashes == [checksum], 'wheel-sbom')
    require(any(name == CRATES['rust'] and locked[name, v][0] is None for name, v in seen), 'wheel-sbom')
    refs = [c.get('bom-ref') for c in [root, *bom['components']]]
    graph = bom.get('dependencies', [])
    require(all(isinstance(ref, str) and ref for ref in refs)
            and len(set(refs)) == len(refs) == len(graph)
            and {row.get('ref') for row in graph} == set(refs), 'wheel-sbom')
    known = set(refs)
    for row in graph:
        targets = row.get('dependsOn', [])
        require(isinstance(targets, list) and len(targets) == len(set(targets))
                and set(targets) <= known, 'wheel-sbom')
    text = unquote(unquote(json.dumps(bom, ensure_ascii=False))).replace('\\\\', '\\').encode()
    local = bool(re.search(DRIVE + rb'|["\s=:(]/(?!/)', text, re.IGNORECASE))
    if local:
        blockers.append('sbom-local-path')
    return {'sha256': sha256(data).hexdigest(), 'components': len(seen), 'local_paths': local}


def inventory(locked, artifacts):
    def hashes(value):
        return [{'alg': 'SHA-256', 'content': value}]

    components = []
    for (name, version), (source, checksum) in sorted(locked.items()):
        require(re.fullmatch(r'[A-Za-z0-9_-]+', name)
                and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:[+\-][0-9a-zA-Z.\-]+)?', version), 'lock-metadata')
        part = {'type': 'library', 'name': name, 'version': version}
        if source is not None:
            require(source == 'registry+https://github.com/rust-lang/crates.io-index'
                    and re.fullmatch('[a-f0-9]{64}', checksum), 'lock-metadata')
            part['hashes'] = hashes(checksum)
        else:
            require(name in CRATES.values(), 'lock-metadata')
        components.append(part)
    for kind in ('wheel', 'npm'):
        native = artifacts[kind]['native']
        components.append({'type': 'file', 'name': native['name'], 'hashes': hashes(native['sha256'])})
    bom = {'bomFormat': 'CycloneDX', 'specVersion': '1.5', 'version': 1, 'components': components}
    return (json.dumps(bom, indent=2, sort_keys=True) + '\n').encode()


def packages(lock):
    packages = toml(lock)['package']
    values = {(p['name'], p['version']): (p.get('source'), p.get('checksum')) for p in packages}
    require(len(values) == len(packages), 'duplicate-lock-entry')
    return values


def check_source(kind, files, versions, locked):
    included = packages(files['Cargo.lock'])
    require(included.items() <= locked.items(), 'lock-mismatch')
    names = ('rust',) if kind == 'crate' else ('rust', 'python')
    sources = {}
    for name in names:
        require((CRATES[name], versions[name]) in included, 'lock-mismatch')
        folder = ROOT / 'crates' / name
        prefix = '' if kind == 'crate' else f'crates/{name}/'
        sources.update({prefix + p.relative_to(folder).as_posix(): p.read_bytes()
                        for p in folder.rglob('*.rs') if 'target' not in p.relative_to(folder).parts})
        manifest = (folder / 'Cargo.toml').read_bytes()
        if kind == 'crate':
            require(files['Cargo.toml.orig'] == manifest, 'source-mismatch')
        else:
            # Maturin stages the README locally and omits the JS crate from the sdist.
            expected = toml(manifest)
            if expected['package'].get('readme') == '../../README.md':
                expected['package']['readme'] = 'README.md'
            require(toml(files[prefix + 'Cargo.toml']) == expected, 'source-mismatch')
    require(sources and sources == {p: d for p, d in files.items() if p.endswith('.rs')}, 'source-mismatch')
    allowed = set(sources) | {'Cargo.toml', 'Cargo.lock', 'README.md'}
    if kind == 'crate':
        allowed.update({'CHANGELOG.md', 'Cargo.toml.orig', '.cargo_vcs_info.json', 'LICENSE-MIT', 'LICENSE-APACHE'})
    else:
        allowed.update({'PKG-INFO', 'pyproject.toml', 'LICENSE/LICENSE-APACHE', 'LICENSE/LICENSE-MIT',
                        'LICENSE/LICENSE.spdx', 'crates/rust/README.md', 'crates/rust/LICENSE-MIT',
                        'crates/rust/LICENSE-APACHE', 'crates/rust/Cargo.toml', 'crates/python/Cargo.toml',
                        'crates/rust/CHANGELOG.md', 'crates/python/CHANGELOG.md'})
        required = {'bindings/python/' + name for name in ('__init__.py', '__init__.pyi', '_taunicorn.pyi', 'py.typed')}
        require(required <= files.keys(), 'missing-payload')
        allowed.update(required)
    require(files.keys() <= allowed, 'unexpected-payload')
    if kind == 'sdist':
        workspace = toml((ROOT / 'Cargo.toml').read_bytes())
        members = workspace['workspace'].get('members', [])
        if 'crates/javascript' in members:
            members.remove('crates/javascript')
        require(toml(files['Cargo.toml']) == workspace, 'source-mismatch')
        require(toml(files['pyproject.toml']) == toml((ROOT / 'pyproject.toml').read_bytes()),
                'source-mismatch')


def check_wheel(files, filename, stem, host_tag):
    info = stem + '.dist-info/'
    record = info + 'RECORD'
    expected = [[record, '', '']]
    for name, data in files.items():
        if name != record:
            digest = base64.urlsafe_b64encode(sha256(data).digest()).decode().rstrip('=')
            expected.append([name, 'sha256=' + digest, str(len(data))])
    require(record in files, 'wheel-record')
    rows = csv.reader(io.StringIO(files[record].decode('utf-8'), newline=''), strict=True)
    require(sorted(rows) == sorted(expected), 'wheel-record')
    require({p.split('/')[0] for p in files if '.dist-info/' in p} == {info[:-1]}, 'wheel-metadata')
    headers = BytesHeaderParser().parsebytes(files[info + 'WHEEL'])
    tags = filename.removeprefix(stem + '-cp39-abi3-').removesuffix('.whl').split('.')
    require(filename.startswith(stem + '-cp39-abi3-') and filename.endswith('.whl')
            and len(set(tags)) == len(tags) and all(re.fullmatch(host_tag, tag, re.ASCII) for tag in tags)
            and headers.get_all('Root-Is-Purelib') == ['false'] and headers.get_all('Wheel-Version') == ['1.0']
            and sorted(headers.get_all('Tag', [])) == sorted('cp39-abi3-' + t for t in tags), 'wheel-tag')
    return 'cp39-abi3-' + '.'.join(tags)


def check_native(kind, files, abi):
    names = [p for p in files if re.search(r'\.(?:node|pyd|so(?:\.\d+)*|dll|dylib|exe)$', p, re.IGNORECASE)]
    windows = abi in ('win32-arm64-msvc', 'win32-x64-msvc')
    module = '_taunicorn.pyd' if windows else '_taunicorn.abi3.so'
    expected = {'wheel': module, 'npm': f'bindings/javascript/taunicorn.{abi}.node'}.get(kind)
    require(names == ([expected] if expected else []), kind + '-native')
    if not expected:
        return None
    binary = files[expected]
    if windows:
        offset = int.from_bytes(binary[60:64], 'little')
        machine = b'\x64\xaa' if abi == 'win32-arm64-msvc' else b'\x64\x86'
        valid = binary.startswith(b'MZ') and binary[offset:offset + 6] == b'PE\0\0' + machine
    elif abi in ('darwin-arm64', 'darwin-x64'):
        cpu = b'\x0c' if abi == 'darwin-arm64' else b'\x07'
        valid = binary.startswith(b'\xcf\xfa\xed\xfe' + cpu + b'\0\0\x01')
    else:
        osabis = {'linux-x64-gnu': (0, 3), 'freebsd-x64': (0, 9)}
        valid = (binary.startswith(b'\x7fELF\x02\x01') and binary[18:20] == b'>\0'
                 and binary[7] in osabis.get(abi, ()))
    require(valid, 'native-header')
    return {'name': Path(expected).name, 'sha256': sha256(binary).hexdigest(),
            'bytes': len(binary), 'local_paths': local_binary(binary)}


def inspect(kind, path, report, host_tag, locked):
    with path.open('rb') as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT, 'archive-limit')
    files = unpack(data, kind == 'wheel')
    result = {'sha256': sha256(data).hexdigest(), 'bytes': len(data), 'files': len(files)}
    prefix = ''
    if kind == 'wheel':
        (key,) = [p for p in files if p.endswith('.dist-info/METADATA')]
        meta = python_metadata(files[key])
    else:
        (prefix,) = {p.partition('/')[0] for p in files}
        files = {p.removeprefix(prefix + '/'): value for p, value in files.items()}
        if kind == 'crate':
            manifest = toml(files['Cargo.toml'])
            meta = manifest['package']
            require(manifest.get('lib', {}).get('name', meta['name']) == 'taunicorn', 'crate-import')
        elif kind == 'sdist':
            meta = python_metadata(files['PKG-INFO'])
        else:
            meta = parse_json(files['package.json'])
    name = 'taunicorn'
    version = meta['version']
    require(meta['name'] == name and meta['license'] == LICENSE, 'package-metadata')
    result.update(name=name, version=version, license=LICENSE)
    stem = f'{name}-{version}'
    if kind != 'wheel':
        require(path.name == stem + KINDS[kind] and prefix == ('package' if kind == 'npm' else stem),
                'archive-name')
    blockers = report['blockers']
    versions = report['source']['versions']
    expected = {'crate': 'rust', 'npm': 'npm'}.get(kind, 'python')
    require(version == versions[expected], 'version-mismatch')
    if kind in ('crate', 'sdist'):
        check_source(kind, files, versions, locked)
        result['cargo_lock_sha256'] = sha256(files['Cargo.lock']).hexdigest()
    if kind == 'crate':
        if '.cargo_vcs_info.json' in files:
            vcs = parse_json(files['.cargo_vcs_info.json'])['git']
            require(re.fullmatch('[0-9a-f]{40}', vcs['sha1']), 'revision')
            result['revision'] = vcs['sha1']
            if vcs.get('dirty', False) is not False:
                blockers.append('dirty-source')
        else:
            blockers.append('missing-revision')
        if not meta.get('publish', True):
            blockers.append('private-crate')
    if kind == 'npm':
        require(meta == parse_json((ROOT / 'package.json').read_bytes()) and type(meta.get('private', False)) is bool
                and meta['main'] in files and meta['types'] in files, 'npm-metadata')
        result['private'] = meta.get('private', False)
        if result['private']:
            blockers.append('private-npm')
        if meta.get('testBuild') or meta.get('publishConfig', {}).get('tag', 'latest') != 'latest':
            blockers.append('test-build')
    if kind in ('sdist', 'wheel'):
        project = toml((ROOT / 'pyproject.toml').read_bytes())['project']
        require(project['name'] == name and project['license'] == LICENSE
                and project.get('version', version) == version and project['requires-python'] == meta['python'],
                'python-metadata')
    if kind == 'wheel':
        result['tag'] = check_wheel(files, path.name, stem, host_tag)
        result['sbom'] = wheel_sbom(files, version, locked, blockers)
    native = check_native(kind, files, report['host'])
    if kind == 'wheel':
        info = stem + '.dist-info/'
        stub = '_taunicorn-stubs/__init__.pyi'
        allowed = {native['name'], '_taunicorn.pyi', stub, 'taunicorn/py.typed',
                   'taunicorn/__init__.py', 'taunicorn/__init__.pyi'}
        require(allowed <= files.keys(), 'missing-payload')
        require(files[stub] == files['_taunicorn.pyi'], 'stub-mismatch')
        allowed.update(info + k for k in ('METADATA', 'WHEEL', 'RECORD', 'sboms/python.cyclonedx.json',
                                          'licenses/LICENSE/LICENSE-MIT', 'licenses/LICENSE/LICENSE-APACHE',
                                          'licenses/LICENSE/LICENSE.spdx'))
        require(files.keys() <= allowed, 'unexpected-payload')
    if kind == 'npm':
        allowed = {'bindings/javascript/' + k for k in ('index.js', 'index.cjs', 'index.d.ts',
                                                         'index.d.cts', native['name'])}
        require(allowed <= files.keys(), 'missing-payload')
        allowed.update({'package.json', 'README.md', 'LICENSE/LICENSE-MIT', 'LICENSE/LICENSE-APACHE',
                        'LICENSE/LICENSE.spdx', 'LICENSE/LICENSE.status'})
        require(files.keys() <= allowed, 'unexpected-payload')
    if native:
        result['native'] = native
        if native['local_paths']:
            blockers.append(kind + '-local-path')
    return result


def audit(dist, report):
    # Before CPython 3.14 FreeBSD included the major version in sys.platform.
    system = 'freebsd' if re.fullmatch(r'freebsd[0-9]+', sys.platform) else sys.platform
    host = (system, platform.machine().lower())
    hosts = {
        ('win32', 'arm64'): ('win32-arm64-msvc', 'win_arm64'),
        ('darwin', 'x86_64'): ('darwin-x64', r'macosx_\d+_\d+_x86_64'),
        ('win32', 'amd64'): ('win32-x64-msvc', 'win_amd64'),
        ('linux', 'x86_64'): ('linux-x64-gnu', r'(?:linux|manylinux(?:_\d+_\d+|2014|2010|1))_x86_64'),
        ('darwin', 'arm64'): ('darwin-arm64', r'macosx_\d+_\d+_arm64'),
        ('freebsd', 'amd64'): ('freebsd-x64', r'freebsd_\d+_\d+(?:_release)?_amd64'),
    }
    require(host in hosts, 'unsupported-host')
    report['host'], host_tag = hosts[host]
    report['source'] = source()
    locked = packages((ROOT / 'Cargo.lock').read_bytes())
    versions = {'npm': parse_json((ROOT / 'package.json').read_bytes())['version']}
    for directory, name in CRATES.items():
        package = toml((ROOT / 'crates' / directory / 'Cargo.toml').read_bytes())['package']
        require(package['name'] == name and package['license'] == LICENSE, 'source-metadata')
        versions[directory] = package['version']
        require(locked.get((name, package['version'])) == (None, None), 'lock-mismatch')
    require(all(re.fullmatch(r'\d+\.\d+\.\d+', v, re.ASCII) for v in versions.values()), 'invalid-version')
    report['source']['versions'] = versions
    if len(set(versions.values())) != 1:
        report['blockers'].append('inconsistent-versions')
    for kind, suffix in KINDS.items():
        paths = [p for p in dist.iterdir() if p.name.lower().endswith(suffix)]
        require(len(paths) == 1 and not paths[0].is_symlink() and paths[0].is_file(), kind + '-count')
        report['artifacts'][kind] = inspect(kind, paths[0], report, host_tag, locked)
    require(len(list(dist.iterdir())) == len(KINDS), 'unexpected-distribution')
    return inventory(locked, report['artifacts'])


def report_bytes(report):
    return json.dumps(report, indent=2, sort_keys=True).replace('\n', os.linesep).encode()


def verify_inventory(path, report, bom):
    sha = os.environ.get('GITHUB_SHA')
    require(sha and report['artifacts']['crate'].get('revision') == sha, 'revision-mismatch')
    # Reconstruct the local evidence from the rescan, never trust its success flag.
    local = report_bytes(dict(report, mode='local-test', ok=True))
    for original, expected in ((path, local), (Path(str(path) + '.cdx.json'), bom)):
        require(not original.is_symlink() and original.is_file() and original.stat().st_size == len(expected)
                and original.read_bytes() == expected, 'inventory-mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dist', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--verify-inventory', type=Path, help='require original local evidence and GITHUB_SHA in strict mode')
    args = parser.parse_args()
    report = {'mode': 'strict' if args.strict else 'local-test', 'artifacts': {}, 'blockers': [], 'ok': False}
    try:
        require(not args.verify_inventory or args.strict, 'strict-required')
        bom = audit(args.dist, report)
        report['inventory_sha256'] = sha256(bom).hexdigest()
        if args.verify_inventory:
            verify_inventory(args.verify_inventory, report, bom)
    except Exception as exc:
        # Never pass unchecked archive strings or parser errors through to CI logs.
        report['error'] = str(exc) if isinstance(exc, Invalid) else 'unreadable-input'
        save(args.report, report)
        raise SystemExit('artifacts: ' + report['error']) from exc
    report['ok'] = not (args.strict and report['blockers'])
    save(args.report, report, bom)
    print('artifacts:', report['mode'], 'integrity-ok', *report['blockers'])
    return 0 if report['ok'] else 1


def save(path, report, bom=None):
    try:
        if path.exists():
            raise FileExistsError
        if bom is not None:
            with Path(str(path) + '.cdx.json').open('xb') as output:
                output.write(bom)
        with path.open('xb') as output:
            output.write(report_bytes(report))
    except OSError:
        raise SystemExit('artifacts: output unavailable or already exists') from None


if __name__ == '__main__':
    sys.exit(main())