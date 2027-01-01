# SPDX-License-Identifier: MIT OR Apache-2.0
"""Reject undocumented declarations or drift in the generated Node reference."""
import runpy
import unittest
from pathlib import Path


class Reference(unittest.TestCase):
    def test_declaration_drift_is_an_error(self):
        render = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/reference.py'))['node_docs']
        expected = {'Server': {'accept': ['timeout_ms']}}
        declaration = 'export declare class Server {\n  /** Wait for a peer. */\n  accept(timeout_ms: number): Promise<Connection>\n}'
        self.assertIn('Wait for a peer.', render(expected, declaration))
        for changed in (declaration.replace('Wait for a peer.', ''), declaration.replace('timeout_ms', 'ms'),
                        declaration.replace('accept(', 'acceptSync(')):
            with self.assertRaises(ValueError):
                render(expected, changed)


if __name__ == '__main__':
    unittest.main()
