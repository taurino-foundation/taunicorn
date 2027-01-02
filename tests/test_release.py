# SPDX-License-Identifier: MIT OR Apache-2.0
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        script = ROOT / 'scripts/release.py'
        self.assertTrue(script.is_file(), 'missing guarded Covector adapter')
        spec = importlib.util.spec_from_file_location('release', script)
        self.r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.r)

    def test_wrong_registry_or_visibility_blocks_versioning(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.r.copy_inputs(ROOT, root)
            path = root / 'package.json'
            for key, value in (('access', 'restricted'), ('registry', 'https://example.invalid/')):
                package = self.r.data(ROOT / 'package.json')
                package['publishConfig'][key] = value
                path.write_text(json.dumps(package), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'npm publication target'):
                    self.r.versions(root)

    def test_package_bump_updates_internal_dependency_only(self):
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'crates/javascript/Cargo.toml'
            path.parent.mkdir(parents=True)
            shutil.copyfile(ROOT / 'crates/javascript/Cargo.toml', path)
            expected = self.r.toml(path)
            expected['package']['version'] = '2.7.4'
            expected['dependencies']['taunicorn']['version'] = '=2.7.4'
            self.r.set_crate(Path(folder), 'javascript', '2.7.4')
            self.assertEqual(self.r.toml(path), expected)

    def test_core_import_name_cannot_diverge_from_package(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'source'
            self.r.copy_inputs(ROOT, root)
            self.r.versions(root)
            manifest = root / 'crates/rust/Cargo.toml'
            with manifest.open('a', encoding='utf-8') as stream:
                stream.write('\n[lib]\nname = "rust"\n')
            with self.assertRaisesRegex(ValueError, 'wrong Rust import'):
                self.r.versions(root)

    def test_consumers_pin_the_workspace_version(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'source'
            self.r.copy_inputs(ROOT, root)
            version = self.r.data(root / 'package.json')['version']
            self.assertEqual(self.r.versions(root), [version] * 4)
            for name in ('crates/python', 'crates/javascript', 'examples/rust', 'benchmark/rust'):
                manifest = root / name / 'Cargo.toml'
                value = self.r.toml(manifest)
                self.assertEqual(value['package']['version'], version)
                self.assertEqual(value['dependencies']['taunicorn']['version'], '=' + version)
                original = manifest.read_bytes()
                manifest.write_bytes(original.replace(('=' + version).encode(), b'=0.0.9'))
                with self.assertRaisesRegex(ValueError, 'dependency'):
                    self.r.versions(root)
                manifest.write_bytes(original)

    def test_patch_minor_major(self):
        for kind, version in [('patch', '2.4.4'), ('minor', '2.5.0'), ('major', '3.0.0')]:
            with self.subTest(kind=kind):
                self.assertEqual(self.r.propose(['2.4.3'] * 4, [kind])[1], version)

    def test_mixed_versions_are_never_valid_for_a_new_proposal(self):
        for values in [['0.1.0'] * 3 + ['1.0.1'], ['1.0.0-rc.1'] * 4, ['02.0.1'] * 4]:
            with self.assertRaises(ValueError):
                self.r.propose(values, ['major'])
        with self.assertRaises(ValueError):
            self.r.propose(['2.0.0'] * 4, [])

    def test_change_schema(self):
        self.assertEqual(self.r.parse('---\nrust: minor\npython: patch\n---\n\nText.')[0],
                         {'rust': 'minor', 'python': 'patch'})
        for text in ['x: major', 'rust: invalid', 'python: patch\npython: minor', 'rust: [patch]']:
            with self.assertRaises(ValueError):
                self.r.parse(f'---\n{text}\n---\n\nText.')
        with self.assertRaises(ValueError):
            self.r.parse('---\nrust: patch\n---\n')

    def test_reject_ambiguous_release_inputs(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source'
            source.mkdir()
            self.r.copy_inputs(ROOT, source)
            cfg = source / '.changes/config.json'
            cfg.write_text('{"packages":{},' + cfg.read_text('utf-8')[1:], encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate JSON key'):
                self.r.inputs(source)
        with self.assertRaisesRegex(ValueError, 'single paragraph'):
            self.r.parse('---\nrust: patch\n---\n\nText.\n\n## Second section')

    def test_validate_all_six_documented_change_templates(self):
        import re

        text = (ROOT / '.changes/README.md').read_text('utf-8')
        notes = re.findall(r'```md\n(.*?)```', text, flags=re.DOTALL)
        self.assertEqual([self.r.parse(t)[0] for t in notes], [
            {'rust': 'patch'}, {'python': 'minor'}, {'taunicorn': 'minor'}, {'rust': 'patch'},
            dict.fromkeys(self.r.PACKAGES, 'patch'), dict.fromkeys(self.r.PACKAGES, 'major'),
        ])

    def test_changelog_needs_the_current_dependency_and_lockstep_note(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            tree = Path(folder)
            marker = '## [2.4.0]\n\n- Together.\n'
            for name in self.r.LOGS:
                path = tree / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(marker, encoding='utf-8')
            changes = {Path('lockstep.md'): (dict.fromkeys(self.r.PACKAGES, 'minor'), 'Together.')}
            with self.assertRaisesRegex(ValueError, 'dependency mismatch'):
                self.r.check_sections(tree, '2.4.0', changes)
            for name in self.r.LOGS[1:]:
                (tree / name).write_text(marker + '\n### Dependencies\n\n- Upgraded to `rust@2.4.0`\n', encoding='utf-8')
            self.r.check_sections(tree, '2.4.0', changes)

    def test_preview_must_bind_archived_changes_logs_and_versions(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source'
            tree = Path(folder) / 'proposal'
            source.mkdir()
            self.r.copy_inputs(ROOT, source)
            (source / '.changes/one.md').write_text('---\nrust: patch\n---\n\nExample.\n', encoding='utf-8')
            self.r.prepare(source, tree)
            for name in ('scripts/build_dist.py', 'scripts/artifacts.py', 'scripts/wheel_paths.py',
                         'scripts/release.py', 'tests/packages.py'):
                self.assertEqual((tree / name).read_bytes(), (ROOT / name).read_bytes(), name)
            version = self.r.data(tree / 'package.json')['version']
            self.assertNotEqual(version, self.r.data(source / 'package.json')['version'])
            manifest = tree / self.r.TEST_PACKAGE
            self.assertEqual(self.r.data(manifest)['version'], version)
            self.r.candidate(tree)
            prepared = manifest.read_bytes()
            manifest.write_bytes((source / self.r.TEST_PACKAGE).read_bytes())
            with self.assertRaisesRegex(ValueError, 'test package version drift'):
                self.r.candidate(tree)
            manifest.write_bytes(prepared)
            archive_dir = next((tree / '.changes/archive').iterdir())
            plan = archive_dir / 'plan.json'
            proof = plan.read_bytes()
            core = tree / 'crates/rust/CHANGELOG.md'
            history = core.read_bytes()
            self.assertIn(b'Example.', history)
            core.write_bytes(history.replace(b'Example.', b'Other.'))
            altered = self.r.data(plan)
            altered['outputs']['crates/rust/CHANGELOG.md'] = self.r.sha(core)
            plan.write_text(json.dumps(altered), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'missing change'):
                self.r.candidate(tree)
            core.write_bytes(history)
            plan.write_bytes(proof)
            log = tree / 'crates/python/CHANGELOG.md'
            original = log.read_bytes()
            log.write_bytes(b'old')
            with self.assertRaises(ValueError):
                self.r.candidate(tree)
            log.write_bytes(original)
            archive, = (tree / '.changes/archive').glob('*/one.md')
            archive.write_bytes(b'unrelated')
            with self.assertRaises(ValueError):
                self.r.candidate(tree)

    def test_readiness_is_fail_closed(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'blocked'
            root.mkdir()
            self.r.copy_inputs(ROOT, root)
            (root / '.changes/blockers.json').write_text('{"P0":["test block"]}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'test block'):
                self.r.readiness(root)


if __name__ == '__main__':
    unittest.main()