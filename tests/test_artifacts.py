# SPDX-License-Identifier: MIT OR Apache-2.0
"""Exercise the CLI on newly generated, non-executable archive fixtures."""
import base64
import hashlib
import io
import json
import os
import platform
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
INFO = 'taunicorn-2.0.0.dist-info/'
SBOM = INFO + 'sboms/python.cyclonedx.json'
LICENSE = 'MIT OR Apache-2.0'
META = f'Name: taunicorn\nVersion: 2.0.0\nLicense-Expression: {LICENSE}\nRequires-Python: >=3.9\n'.encode()
HOSTS = {
    'win32': ('win_amd64', 'win32-x64-msvc', b'MZ' + bytes(58) + b'@\0\0\0PE\0\0d\x86'),
    'linux': ('manylinux_2_28_x86_64', 'linux-x64-gnu', b'\x7fELF\x02\x01' + bytes(12) + b'>\0'),
    'darwin': ('macosx_11_0_arm64', 'darwin-arm64', b'\xcf\xfa\xed\xfe\x0c\0\0\x01'),
    'freebsd': ('freebsd_14_0_amd64', 'freebsd-x64', b'\x7fELF\x02\x01' + bytes(12) + b'>\0'),
}

if sys.platform == 'win32' and platform.machine().lower() == 'arm64':
    HOSTS['win32'] = ('win_arm64', 'win32-arm64-msvc', b'MZ' + bytes(58) + b'@\0\0\0PE\0\0\x64\xaa')
if sys.platform == 'darwin' and platform.machine().lower() == 'x86_64':
    HOSTS['darwin'] = ('macosx_11_0_x86_64', 'darwin-x64', b'\xcf\xfa\xed\xfe\x07\0\0\x01')


def tar(path, prefix, members):
    with tarfile.open(path, 'w:gz') as archive:
        for name, data in members:
            item = tarfile.TarInfo(prefix + '/' + name)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))


class Artifacts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dist = self.root / 'dist'
        self.dist.mkdir()
        self.assertTrue((ROOT / 'scripts/artifacts.py').is_file(), 'missing artifacts CLI')
        (self.root / 'scripts').mkdir()
        shutil.copyfile(ROOT / 'scripts/artifacts.py', self.root / 'scripts/artifacts.py')
        self.fixtures('freebsd' if re.fullmatch(r'freebsd[0-9]+', sys.platform) else sys.platform)

    def fixtures(self, host):
        self.tag, abi, binary = HOSTS[host]
        self.module = '_taunicorn.pyd' if host == 'win32' else '_taunicorn.abi3.so'
        self.addon = f'bindings/javascript/taunicorn.{abi}.node'
        self.wheel = self.dist / f'taunicorn-2.0.0-cp39-abi3-{self.tag}.whl'
        self.whl = {self.module: binary, INFO + 'METADATA': META,
                    INFO + 'WHEEL': f'Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: cp39-abi3-{self.tag}\n'.encode()}
        # Mutations below intentionally corrupt the nested JSON graph.
        self.component = {'name': 'python', 'version': '2.0.0', 'bom-ref': 'py'}
        self.bom = {'bomFormat': 'CycloneDX', 'specVersion': '1.5', 'version': 1,
                    'metadata': {'component': self.component},
                    'dependencies': [{'ref': 'py', 'dependsOn': ['core']}, {'ref': 'core'}],
                    'components': [{'type': 'library', 'name': 'taunicorn', 'version': '2.0.0', 'bom-ref': 'core'}]}
        self.npm = {'name': 'taunicorn', 'version': '2.0.0', 'license': LICENSE, 'private': False,
                    'main': 'bindings/javascript/index.cjs', 'types': 'bindings/javascript/index.d.ts'}
        self.node = {self.addon: binary, self.npm['main']: b'cjs', self.npm['types']: b'dts',
                     'bindings/javascript/index.js': b'js', 'bindings/javascript/index.d.cts': b'dcts'}
        project = f'[project]\nname="taunicorn"\ndynamic=["version"]\nlicense="{LICENSE}"\nrequires-python=">=3.9"\n'.encode()
        self.sdist = {'PKG-INFO': META, 'pyproject.toml': project, 'Cargo.toml': b'[workspace]\n'}
        for name in ('__init__.py', '__init__.pyi', '_taunicorn.pyi', 'py.typed'):
            installed = name if name == '_taunicorn.pyi' else 'taunicorn/' + name
            self.whl[installed] = self.sdist['bindings/python/' + name] = b'' if name == 'py.typed' else b'# facade'
        self.whl['_taunicorn-stubs/__init__.pyi'] = self.whl['_taunicorn.pyi']
        lock = b'version = 4\n'
        for name in ('rust', 'python', 'javascript'):
            package_name = 'taunicorn' if name == 'rust' else name
            manifest = f'[package]\nname="{package_name}"\nversion="2.0.0"\nlicense="{LICENSE}"\n'.encode()
            lock += f'[[package]]\nname="{package_name}"\nversion="2.0.0"\n'.encode()
            path = f'crates/{name}/Cargo.toml'
            self.put(path, manifest)
            self.put(f'crates/{name}/src/lib.rs', b'// source')
            if name == 'rust':
                self.crate = {'Cargo.toml': manifest, 'Cargo.toml.orig': manifest,
                              'Cargo.lock': lock, 'src/lib.rs': b'// source'}
            if name != 'javascript':
                self.sdist[path] = manifest
                self.sdist[f'crates/{name}/src/lib.rs'] = b'// source'
                self.sdist['Cargo.lock'] = lock
        for name in ('pyproject.toml', 'Cargo.toml'):
            self.put(name, self.sdist[name])
        self.crate['.cargo_vcs_info.json'] = json.dumps({'git': {'sha1': 'b' * 40}}).encode()
        lock += (b'[[package]]\nname="dep"\nversion="1.0.0"\n'
                 b'source="registry+https://github.com/rust-lang/crates.io-index"\nchecksum="' + b'a' * 64 + b'"\n')
        self.put('Cargo.lock', lock)
        for name in ('uv.lock', 'yarn.lock', '.cargo/config.toml', 'rust-toolchain.toml'):
            self.put(name, b'# fixture')

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def build_archives(self, record=None, extra=()):
        package = json.dumps(self.npm).encode()
        self.put('package.json', package)
        tar(self.dist / 'taunicorn-2.0.0.crate', 'taunicorn-2.0.0', self.crate.items())
        tar(self.dist / 'taunicorn-2.0.0.tar.gz', 'taunicorn-2.0.0', self.sdist.items())
        tar(self.dist / f"taunicorn-{self.npm['version']}.tgz", 'package',
            [('package.json', package), *self.node.items(), *extra])
        files = self.whl.copy()
        if self.bom is not None:
            files[SBOM] = json.dumps(self.bom).encode()
        rows = []
        with zipfile.ZipFile(self.wheel, 'w') as archive:
            for name, data in files.items():
                archive.writestr(name, data)
                digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
                rows.append(f'{name},sha256={digest},{len(data)}\n')
            rows.append(INFO + 'RECORD,,\n')
            archive.writestr(INFO + 'RECORD', ''.join(record(rows) if record else rows))

    def check_cli(self, *, strict=False, exit_code=0, record=None, extra=()):
        self.build_archives(record, extra)
        return self.scan(strict=strict, exit_code=exit_code)

    def scan(self, *, strict=False, exit_code=0, verify=None, sha='b' * 40):
        report = self.root / f'report-{len(list(self.root.glob("report*")))}.json'
        args = [sys.executable, '-I', '-B', 'scripts/artifacts.py', 'dist', '--report', report.name]
        if strict:
            args.append('--strict')
        if verify:
            args.extend(['--verify-inventory', verify.name])
        env = os.environ.copy()
        if sha is None:
            env.pop('GITHUB_SHA', None)
        else:
            env['GITHUB_SHA'] = sha
        result = subprocess.run(args, check=False, cwd=self.root, capture_output=True, env=env)
        self.assertEqual(result.returncode, exit_code)
        raw = report.read_bytes()
        for stream in (result.stdout, result.stderr, raw):
            self.assertFalse(b'LEAK_MARKER' in stream or self.root.name.encode() in stream)
        self.output = report
        return json.loads(raw)

    def test_crate_cannot_change_import_name_only(self):
        self.crate['Cargo.toml'] += b'[lib]\nname="rust"\n'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'crate-import')

    def test_scoped_package_rejected_even_if_manifest_agrees(self):
        self.npm['name'] = '@unexpected/taunicorn'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'package-metadata')

    def test_hashes_actual_bytes_and_records_source_inputs(self):
        result = self.check_cli()
        self.assertEqual(result['mode'], 'local-test')
        self.assertEqual(result['blockers'], [])
        self.assertEqual(set(result['artifacts']), {'wheel', 'sdist', 'crate', 'npm'})
        self.assertEqual({a['name'] for a in result['artifacts'].values()}, {'taunicorn'})
        wheel = result['artifacts']['wheel']
        self.assertEqual(wheel['sha256'], hashlib.sha256(self.wheel.read_bytes()).hexdigest())
        self.assertEqual(wheel['native']['sha256'], hashlib.sha256(self.whl[self.module]).hexdigest())
        self.assertEqual(wheel['version'], '2.0.0')
        self.assertEqual(result['source']['locks']['Cargo.lock'],
                         hashlib.sha256((self.root / 'Cargo.lock').read_bytes()).hexdigest())
        self.put('crates/javascript/src/lib.rs', b'// changed')
        self.assertNotEqual(result['source']['sha256'], self.check_cli()['source']['sha256'])

    def test_record_must_cover_every_member_once_with_actual_hash_and_size(self):
        for mutate in (lambda rows: rows[1:], lambda rows: rows + rows[:1],
                       lambda rows: [rows[0].replace('sha256=', 'sha256=x'), *rows[1:]],
                       lambda rows: [rows[0].rsplit(',', 1)[0] + ',0\n', *rows[1:]]):
            self.assertEqual(self.check_cli(record=mutate, exit_code=1)['error'], 'wheel-record')

    def test_rejects_duplicate_and_unsafe_tar_members(self):
        for name, error in ((self.addon, 'duplicate-member'), ('../LEAK_MARKER', 'unsafe-member')):
            self.assertEqual(self.check_cli(extra=[(name, b'x')], exit_code=1)['error'], error)

    def test_native_architecture_cannot_be_substituted(self):
        api = runpy.run_path(str(ROOT / 'scripts/artifacts.py'))
        for prefix, arm, intel, a, b in (
            (b'MZ' + bytes(58) + b'@\0\0\0PE\0\0', b'\x64\xaa', b'd\x86', 'win32-arm64-msvc', 'win32-x64-msvc'),
            (b'\xcf\xfa\xed\xfe', b'\x0c\0\0\x01', b'\x07\0\0\x01', 'darwin-arm64', 'darwin-x64'),
        ):
            for abi, right, wrong in ((a, arm, intel), (b, intel, arm)):
                with self.subTest(abi=abi):
                    name = f'bindings/javascript/taunicorn.{abi}.node'
                    api['check_native']('npm', {name: prefix + right}, abi)
                    with self.assertRaisesRegex(api['Invalid'], 'native-header'):
                        api['check_native']('npm', {name: prefix + wrong}, abi)

    def test_elf_osabi_must_match_target(self):
        api = runpy.run_path(str(ROOT / 'scripts/artifacts.py'))
        header = HOSTS['linux'][2]
        for abi, allowed in (('linux-x64-gnu', (0, 3)), ('freebsd-x64', (0, 9)), ('unknown-x64', ())):
            for kind, name in (('npm', f'bindings/javascript/taunicorn.{abi}.node'), ('wheel', '_taunicorn.abi3.so')):
                for osabi in (0, 3, 9, 255):
                    binary = header[:7] + bytes([osabi]) + header[8:]
                    with self.subTest(kind=kind, abi=abi, osabi=osabi):
                        if osabi in allowed:
                            api['check_native'](kind, {name: binary}, abi)
                        else:
                            with self.assertRaisesRegex(api['Invalid'], 'native-header'):
                                api['check_native'](kind, {name: binary}, abi)
                for length in (7, 19):
                    with self.subTest(kind=kind, abi=abi, length=length), \
                            self.assertRaisesRegex(api['Invalid'], 'native-header'):
                        api['check_native'](kind, {name: header[:length]}, abi)

    def test_host_native_name_count_and_header(self):
        self.whl['extra.node'] = b'wrong'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'wheel-native')
        del self.whl['extra.node']
        self.node['other.node'] = self.node.pop(self.addon)
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'npm-native')
        del self.node['other.node']
        self.node[self.addon] = b'LEAK_MARKER'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'native-header')

    def test_wheel_host_tag_must_match_filename_and_metadata(self):
        self.whl[INFO + 'WHEEL'] = b'Root-Is-Purelib: false\nTag: cp39-abi3-any\n'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'wheel-tag')

    def test_freebsd_hosts_check_all_four_packages(self):
        self.fixtures('freebsd')
        self.put('tests/packages.py', (ROOT / 'tests/packages.py').read_bytes())
        for path, data in {**self.sdist, **self.node}.items():
            if path.startswith('bindings/'):
                self.put(path, data)
        for name in ('LICENSE-MIT', 'LICENSE-APACHE'):
            path = 'LICENSE/' + name
            data = name.encode()
            self.put(path, data)
            self.crate[name] = self.sdist[path] = self.node[path] = self.whl[INFO + 'licenses/' + path] = data
        self.build_archives()
        api = runpy.run_path(str(self.root / 'scripts/artifacts.py'))
        for host, machine, valid in (('freebsd14', 'amd64', True), ('freebsd', 'amd64', True),
                                     ('freebsd14extra', 'amd64', False), ('freebsd14', 'arm64', False)):
            with self.subTest(host=host, machine=machine), patch.object(sys, 'platform', host), \
                    patch.object(platform, 'machine', return_value=machine), \
                    patch.object(sys, 'argv', ['packages.py', str(self.dist)]), redirect_stdout(io.StringIO()):
                report = {'artifacts': {}, 'blockers': []}
                with self.subTest(check='artifacts'):
                    if valid:
                        api['audit'](self.dist, report)
                        self.assertEqual(report['host'], 'freebsd-x64')
                    else:
                        with self.assertRaisesRegex(api['Invalid'], 'unsupported-host'):
                            api['audit'](self.dist, report)
                with self.subTest(check='packages'):
                    if valid:
                        runpy.run_path(str(self.root / 'tests/packages.py'))
                    else:
                        with self.assertRaisesRegex(AssertionError, 'unsupported package host'):
                            runpy.run_path(str(self.root / 'tests/packages.py'))

    def test_freebsd_release_tag_is_narrow_and_must_match_wheel_metadata(self):
        self.fixtures('freebsd')
        api = runpy.run_path(str(self.root / 'scripts/artifacts.py'))
        release = 'freebsd_14_4_release_amd64'
        for tag, header in ((release, release), (self.tag, self.tag), (release, self.tag),
                            ('freebsd_14__4_amd64', None), ('freebsd_14_4_debug_amd64', None),
                            ('freebsd_14_4_release_arm64', None), ('freebsd_14_4_release_extra_amd64', None)):
            with self.subTest(tag=tag, header=header), patch.object(sys, 'platform', 'freebsd'), \
                    patch.object(platform, 'machine', return_value='amd64'):
                self.wheel.unlink(missing_ok=True)
                self.wheel = self.dist / f'taunicorn-2.0.0-cp39-abi3-{tag}.whl'
                self.whl[INFO + 'WHEEL'] = f'Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: cp39-abi3-{header or tag}\n'.encode()
                self.build_archives()
                report = {'artifacts': {}, 'blockers': []}
                if header == tag:
                    api['audit'](self.dist, report)
                    self.assertEqual(report['artifacts']['wheel']['tag'], 'cp39-abi3-' + tag)
                else:
                    with self.assertRaisesRegex(api['Invalid'], 'wheel-tag'):
                        api['audit'](self.dist, report)

    def test_generic_wheel_tag_rejected_even_when_consistent(self):
        self.whl[INFO + 'WHEEL'] = b'Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: cp39-abi3-any\n'
        self.wheel = self.dist / 'taunicorn-2.0.0-cp39-abi3-any.whl'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'wheel-tag')

    def test_source_metadata_and_lock_must_match_archive(self):
        self.crate['src/lib.rs'] = b'changed'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'source-mismatch')
        self.crate['src/lib.rs'] = b'// source'
        self.sdist['Cargo.lock'] = self.sdist['Cargo.lock'].replace(b'2.0.0', b'2.0.1')
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'lock-mismatch')
        self.sdist['Cargo.lock'] = self.sdist['Cargo.lock'].replace(b'2.0.1', b'2.0.0')
        self.whl[INFO + 'METADATA'] += b'Name: LEAK_MARKER\n'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'python-metadata')

    def test_strict_clean_inventory_covers_lock_and_both_modules(self):
        report = self.check_cli(strict=True)
        self.assertTrue(report['ok'])
        self.assertEqual(report['blockers'], [])
        inventory = Path(str(self.output) + '.cdx.json').read_bytes()
        self.assertEqual(report['inventory_sha256'], hashlib.sha256(inventory).hexdigest())
        self.assertNotIn(self.root.name.encode(), inventory)
        bom = json.loads(inventory)
        self.assertEqual(bom['bomFormat'], 'CycloneDX')
        components = {c['name']: c for c in bom['components']}
        self.assertEqual(components['dep']['hashes'][0]['content'], 'a' * 64)
        self.assertEqual(components[self.module]['hashes'][0]['content'],
                         hashlib.sha256(self.whl[self.module]).hexdigest())
        self.assertIn(Path(self.addon).name, components)

    def test_staging_requires_both_original_inventory_files(self):
        self.check_cli()
        original = self.output
        self.assertTrue(self.scan(strict=True, verify=original)['ok'])
        for path in (original, Path(str(original) + '.cdx.json')):
            data = path.read_bytes()
            with self.subTest(file=path.name):
                path.unlink()
                self.assertEqual(self.scan(strict=True, verify=original, exit_code=1)['error'], 'inventory-mismatch')
                self.assertFalse(path.exists())
                for stale in (data.replace(b'taunicorn', b'Taunicorn', 1), b'LEAK_MARKER'):
                    path.write_bytes(stale)
                    self.assertEqual(self.scan(strict=True, verify=original, exit_code=1)['error'], 'inventory-mismatch')
                    self.assertTrue(path.read_bytes() == stale)
                path.write_bytes(data)

    def test_staging_rescans_archives_and_requires_the_workflow_revision(self):
        self.check_cli()
        original = self.output
        self.assertEqual(self.scan(verify=original, exit_code=1)['error'], 'strict-required')
        for sha in (None, 'c' * 40, 'LEAK_MARKER'):
            with self.subTest(sha=sha):
                result = self.scan(strict=True, verify=original, sha=sha, exit_code=1)
                self.assertEqual(result['error'], 'revision-mismatch')
        self.crate['README.md'] = b'changed after the local scan'
        tar(self.dist / 'taunicorn-2.0.0.crate', 'taunicorn-2.0.0', self.crate.items())
        self.assertEqual(self.scan(strict=True, verify=original, exit_code=1)['error'], 'inventory-mismatch')

    def test_staging_rejects_private_npm_even_when_the_local_scan_succeeds(self):
        self.npm['private'] = True
        local = self.check_cli()
        self.assertTrue(local['ok'])
        self.assertEqual(local['blockers'], ['private-npm'])
        strict = self.scan(strict=True, verify=self.output, exit_code=1)
        self.assertFalse(strict['ok'])
        self.assertEqual(strict['blockers'], local['blockers'])

    def test_private_and_inconsistent_packages_are_never_candidates(self):
        self.npm.update(private=True, version='2.0.1')
        report = self.check_cli()
        self.assertTrue(report['ok'])
        self.assertCountEqual(report['blockers'], ['private-npm', 'inconsistent-versions'])
        strict = self.check_cli(strict=True, exit_code=1)
        self.assertFalse(strict['ok'])
        self.assertEqual(report['blockers'], strict['blockers'])

    def test_missing_sbom_or_unproven_source_blocks_strict(self):
        self.bom = None
        del self.crate['.cargo_vcs_info.json']
        self.npm['publishConfig'] = {'tag': 'test'}
        self.assertCountEqual(self.check_cli()['blockers'], ['missing-sbom', 'missing-revision', 'test-build'])
        self.check_cli(strict=True, exit_code=1)

    def test_dependency_graph_must_resolve_to_unique_components(self):
        for rows in ([], [{'ref': 'py'}], [{'ref': 'py'}, {'ref': 'core'}, {'ref': 'core'}],
                     [{'ref': 'py', 'dependsOn': ['absent']}, {'ref': 'core'}]):
            with self.subTest(rows=rows):
                self.bom['dependencies'] = rows
                self.assertEqual(self.check_cli(strict=True, exit_code=1)['error'], 'wheel-sbom')

    def test_source_distributions_reject_unexpected_inputs(self):
        for package in (self.sdist, self.crate):
            with self.subTest(package=next(iter(package))):
                package['other.txt'] = b'not part of the build'
                self.assertEqual(self.check_cli(exit_code=1)['error'], 'unexpected-payload')
            del package['other.txt']

    def test_bad_sbom_identity_and_components_fail_integrity(self):
        self.component['version'] = '2.0.1'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'wheel-sbom')
        self.component['version'] = '2.0.0'
        self.bom['components'] = []
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'wheel-sbom')

    def test_local_paths_in_decoded_json_and_native_bytes_do_not_escape(self):
        self.bom['metadata']['path'] = 'path+file%3A%2F%2F%2Fprivate%2FLEAK_MARKER'
        self.whl[self.module] += 'D:\\build\\LEAK_MARKER'.encode('utf-16le')
        self.node[self.addon] += b'/home/LEAK_MARKER/work'
        local = self.check_cli()
        self.assertTrue(local['ok'])
        self.assertCountEqual(local['blockers'], ['sbom-local-path', 'wheel-local-path', 'npm-local-path'])
        self.assertTrue(local['artifacts']['wheel']['sbom']['local_paths'])
        self.assertTrue(local['artifacts']['npm']['native']['local_paths'])
        self.assertTrue(local['artifacts']['wheel']['native']['local_paths'])
        self.assertNotIn(b'LEAK_MARKER', Path(str(self.output) + '.cdx.json').read_bytes())
        strict = self.scan(strict=True, verify=self.output, exit_code=1)
        self.assertFalse(strict['ok'])
        self.assertEqual(strict['blockers'], local['blockers'])

    def test_dist_is_exactly_the_four_archives(self):
        self.put('dist/other.zip', b'unreviewed data')
        self.assertEqual(self.check_cli(strict=True, exit_code=1)['error'], 'unexpected-distribution')

    def test_installed_native_stubs_must_agree(self):
        self.whl['_taunicorn-stubs/__init__.pyi'] = b'from other import Connection'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'stub-mismatch')

    def test_public_bindings_cannot_be_omitted(self):
        for package in (self.whl, self.sdist, self.node):
            for path in list(package):
                if not path.endswith(('.py', '.pyi', '.typed', '.js', '.cjs', '.ts', '.cts')):
                    continue
                with self.subTest(path=path):
                    original = package.pop(path)
                    try:
                        error = 'npm-metadata' if path in (self.npm['main'], self.npm['types']) else 'missing-payload'
                        self.assertEqual(self.check_cli(strict=True, exit_code=1)['error'], error)
                    finally:
                        package[path] = original

    def test_untracked_wheel_or_npm_payload_rejected(self):
        self.whl['unexpected.pth'] = b'not part of the package'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'unexpected-payload')
        del self.whl['unexpected.pth']
        self.node['extra.js'] = b'not part of the package'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'unexpected-payload')

    def test_windows_pipe_and_machine_code_are_not_build_paths(self):
        self.node[self.addon] += b'Caused by:/_tu/cargo' + b'Caused by:/_builder\\.cargo\\src' + rb'\\.\pipe\name' + rb'\\?\x' + b'\x00'
        self.whl[self.module] += b'\\\\\xeb@f\xc7\x06\\' + b'\\\\\\pipe\\failed to deallocate SID'
        self.check_cli(strict=True)

    def test_instruction_bytes_are_not_drive_paths(self):
        # Captured in both release binaries: a drive-like prefix followed by
        # a carriage return, not a component of a Win32 file path.
        code = bytes.fromhex('46 8a 1c 0f 47 3a 5c 0d 00 74 ea 4c')
        self.node[self.addon] += code
        self.whl[self.module] += code
        self.check_cli(strict=True)
        self.node[self.addon] += rb'G:\private\source.rs'
        self.whl[self.module] += 'G:/private/source.rs'.encode('utf-16le')
        report = self.check_cli(strict=True, exit_code=1)
        self.assertCountEqual(report['blockers'], ['npm-local-path', 'wheel-local-path'])

    def test_unc_and_windows_roots_remain_blocked(self):
        for path in (rb'\\host\share', rb'\\host\share\src', rb'C:\_builder\own', rb'\\?\C:\Users\dev', b'C:/build-local/src',
                     rb'\\?\UNC\host\share', b'G:/', 'D:/Users/dev'.encode('utf-16le'),
                     'G:/\u0101bc/source.rs'.encode('utf-16le')):
            original = self.node[self.addon]
            with self.subTest(path=path):
                self.node[self.addon] = original + path + b'\x00'
                self.assertIn('npm-local-path', self.check_cli(strict=True, exit_code=1)['blockers'])
            self.node[self.addon] = original

    def test_utf16_unc_share_names_are_checked_as_code_units(self):
        # U+0101 starts with a control-like byte, U+012F with a slash-like byte.
        self.node[self.addon] += (r'\\host' + '\\\u0101bc' + r'\src.rs').encode('utf-16le')
        self.whl[self.module] += b'!' + (r'\\?\UNC\host' + '\\\u012fbc').encode('utf-16le')
        report = self.check_cli(strict=True, exit_code=1)
        self.assertCountEqual(report['blockers'], ['npm-local-path', 'wheel-local-path'])

    def test_utf16_pipe_literals_are_not_unc_shares(self):
        self.node[self.addon] += r'\\.\pipe\name'.encode('utf-16le')
        self.whl[self.module] += r'\\\pipe\name'.encode('utf-16le')
        self.check_cli(strict=True)

    def test_plain_https_urls_are_not_local_paths(self):
        self.bom['metadata']['url'] = 'https://example.org/users/test'
        self.assertFalse(self.check_cli(strict=True)['artifacts']['wheel']['sbom']['local_paths'])

    def test_second_archive_and_versioned_native_library_rejected(self):
        self.whl['extra.so.1'] = b'other'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'wheel-native')
        self.put('dist/other.whl', b'other')
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'wheel-count')

    def test_sdist_cannot_add_sources_or_change_build_manifest(self):
        self.sdist['crates/python/src/extra.rs'] = b'// untracked'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'source-mismatch')
        del self.sdist['crates/python/src/extra.rs']
        self.sdist['Cargo.toml'] += b'[profile.release]\nlto=false\n'
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'source-mismatch')

    def test_dirty_revision_blocks_strict_and_existing_reports_are_untouched(self):
        self.crate['.cargo_vcs_info.json'] = json.dumps({'git': {'sha1': 'c' * 40, 'dirty': True}}).encode()
        report = self.check_cli(strict=True, exit_code=1)
        self.assertEqual(report['blockers'], ['dirty-source'])
        before = self.output.read_bytes()
        result = subprocess.run([sys.executable, '-I', '-B', 'scripts/artifacts.py', 'dist',
                                 '--report', self.output.name], check=False, cwd=self.root, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.output.read_bytes(), before)

    def test_malformed_sbom_does_not_log_untrusted_fields(self):
        self.bom = {'LEAK_MARKER': 'LEAK_MARKER'}
        self.assertEqual(self.check_cli(exit_code=1)['error'], 'unreadable-input')


if __name__ == '__main__':
    unittest.main()