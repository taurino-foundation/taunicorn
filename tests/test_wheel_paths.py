# SPDX-License-Identifier: MIT OR Apache-2.0
import importlib.util
import unittest
from pathlib import Path


class WheelPaths(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / 'scripts/wheel_paths.py'
        self.assertTrue(path.is_file(), 'missing path-neutral SBOM build step')
        spec = importlib.util.spec_from_file_location('wheel_paths', path)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def test_graph(self):
        key = 'path+file:///build/root/crates/rust#0.1.0'
        obj = {'components': [{'bom-ref': key, 'name': 'rust', 'version': '0.1.0',
                               'purl': 'pkg:cargo/rust@0.1.0?download_url=file://../rust'}],
               'dependencies': [{'ref': key, 'dependsOn': ['other']}]}
        result = self.mod.normalize(obj)
        component = result['components'][0]
        self.assertEqual(component['bom-ref'], result['dependencies'][0]['ref'])
        self.assertNotIn('file:', str(result))
        self.assertIn('crates/rust', str(result))
        self.assertEqual(result['dependencies'][0]['dependsOn'], ['other'])

    def test_package_name_differs_from_directory(self):
        key = 'path+file:///build/root/crates/rust#taunicorn@0.1.0'
        self.assertEqual(self.mod.normalize(key), 'workspace:crates/rust#taunicorn@0.1.0')
        purl = 'pkg:cargo/taunicorn@0.1.0?download_url=file://../rust'
        self.assertEqual(self.mod.normalize(purl), 'pkg:cargo/taunicorn@0.1.0#crates/rust')
        for invalid in (key.replace('taunicorn', 'other'), purl.replace('../rust', '../other')):
            with self.assertRaises(ValueError):
                self.mod.normalize(invalid)

    def test_web_links_survive_and_bin_targets_get_stable_ids(self):
        url = 'https://github.com/jbolda/covector'
        self.assertEqual(self.mod.normalize(url), url)
        key = 'pkg:cargo/python@0.1.0?download_url=file://.#src/lib.rs'
        self.assertEqual(self.mod.normalize(key), 'pkg:cargo/python@0.1.0#crates/python/src/lib.rs')
        for path in ('pkg:cargo/python@0.1.0?download_url=file:///unrelated',
                     'pkg:cargo/python@0.1.0?download_url=file://.#../../other', 'C:/tmp/file'):
            with self.assertRaises(ValueError):
                self.mod.normalize(path)

    def test_unknown_local_path_stops_build(self):
        with self.assertRaises(ValueError):
            self.mod.normalize({'unexpected': 'file:///unmapped/local/component'})

    def test_integrity(self):
        with self.assertRaises(ValueError):
            self.mod.check_record({'x': b'changed', 'dir/RECORD': b'x,sha256=stale,7\ndir/RECORD,,\n'}, 'dir/RECORD')


if __name__ == '__main__':
    unittest.main()
