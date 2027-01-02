# SPDX-License-Identifier: MIT OR Apache-2.0
"""Policy regressions supplement actionlint; these are not hosted runner results."""
import json
import re
import unittest
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / '.github/workflows'


class Workflows(unittest.TestCase):
    def test_isolated_read_only_workflows(self):
        paths = {p.name: p for p in WF.glob('*.y*ml')}
        self.assertTrue({'ci.yml', 'changes.yml', 'release-preview.yml', 'readiness.yml'} <= paths.keys())
        for path in paths.values():
            with self.subTest(path=path.name):
                text = path.read_text('utf-8')
                self.assertIn('permissions:\n  contents: read', text)
                self.assertNotRegex(text, r'(?i)\bwrite\b|secrets\b|pull_request_target|\bpublish\s+--|\b(?:npm|cargo|uv|covector) publish|git (?:push|tag|commit)')
                for ref in re.findall(r'uses: (\S+)', text):
                    if not ref.startswith('./.github/workflows/'):
                        self.assertRegex(ref, r'^[^@]+@[0-9a-f]{40}$')
                self.assertEqual(text.count('actions/checkout@'), text.count('persist-credentials: false'))

    def test_readiness_depends_on_actual_tests_and_strict_archives(self):
        readiness = (WF / 'readiness.yml').read_text('utf-8')
        self.assertIn('on: workflow_dispatch', readiness)
        self.assertIn('strict: true', readiness)
        self.assertIn('needs: native', readiness)
        self.assertIn('scripts/release.py readiness', readiness)
        ci = (WF / 'ci.yml').read_text('utf-8')
        for token in ('workflow_call:', 'scripts/build_dist.py', 'tests/examples.py --timeouts',
                      'mypy.stubtest', 'scripts/artifacts.py', '--strict', 'tests/contract.py',
                      'tests/test_artifacts.py', 'tests/test_wheel_paths.py', 'tests/test_ci.py',
                      'uv audit --locked', 'npm audit --all --recursive', 'cargo-audit audit',
                      'benchmark/run.py --quick', 'benchmark/rust/Cargo.lock', 'tests/test_benchmark.py'):
            self.assertIn(token, ci)
        self.assertIn('scripts/release.py validate', (WF / 'changes.yml').read_text('utf-8'))
        preview = (WF / 'release-preview.yml').read_text('utf-8')
        for action in ('plan', 'prepare', 'candidate'):
            self.assertIn('scripts/release.py ' + action, preview)

    def test_public_package_and_rust_import_names(self):
        import subprocess

        meta = json.loads(subprocess.check_output(
            ['cargo', 'metadata', '--locked', '--offline', '--no-deps', '--format-version', '1'], cwd=ROOT,
        ))
        core, = [pkg for pkg in meta['packages'] if Path(pkg['manifest_path']).parent.name == 'rust']
        self.assertEqual(core['name'], 'taunicorn')
        self.assertEqual([t['name'] for t in core['targets'] if 'lib' in t['kind']], ['taunicorn'])
        npm = json.loads((ROOT / 'package.json').read_bytes())
        self.assertEqual(npm['name'], 'taunicorn')
        self.assertEqual(npm['publishConfig'], {'registry': 'https://registry.npmjs.org/', 'access': 'public'})
        self.assertEqual(tomllib.loads((ROOT / 'pyproject.toml').read_text('utf-8'))['project']['name'], 'taunicorn')

    def test_freebsd_bootstraps_the_locked_wheel_backend(self):
        build = tomllib.loads((ROOT / 'pyproject.toml').read_text('utf-8'))['build-system']
        lock = tomllib.loads((ROOT / 'uv.lock').read_text('utf-8'))
        backend, = [pkg for pkg in lock['package'] if pkg['name'] == build['build-backend']]
        version = backend['version']
        self.assertIn(f'maturin=={version}', build['requires'])
        job = (WF / 'ci.yml').read_text('utf-8').split('\n  freebsd:', 1)[1]
        source = backend['sdist']
        pinned = source['url'] + '#' + source['hash'].replace(':', '=')
        self.assertTrue(pinned in job, 'FreeBSD must install the hash-pinned sdist from uv.lock')
        self.assertIn('--features sbom', job)
        self.assertIn(f"'maturin {version}'", job)
        self.assertNotIn('target/tools/bin:$PATH', job, 'The pip-less tool venv must not shadow system Python')
        self.assertIn('--python target/tools wheel --no-build-isolation', job)
        self.assertIn('target/env/bin/python -I tests/contract.py target/consumer target/peer', job)

    def test_documented_contract(self):
        docs = (ROOT / 'docs/API.md').read_text('utf-8')
        contract = json.loads((ROOT / 'tests/contract.json').read_text())
        for methods in contract['api'].values():
            for name, args in methods.items():
                self.assertIn('.' + name + '(' + ', '.join(args) + ')', docs)
        for code in ('INVALID_ARGUMENT', 'ACCESS_DENIED', 'TIMEOUT', 'LIMIT', 'RUNTIME', 'IO', 'CLOSED'):
            self.assertIn('`' + code + '`', docs)


if __name__ == '__main__':
    unittest.main()