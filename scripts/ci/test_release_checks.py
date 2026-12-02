"""Exercise release policies without authenticating to or writing to a registry."""

import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import release_checks


class ReleaseChecksTest(unittest.TestCase):
    def test_approval_rejects_admin_bypass_or_self_review(self):
        script = Path(__file__).with_name("release_checks.py")
        rule = {
            "type": "required_reviewers",
            "reviewers": [{"type": "Team"}],
            "prevent_self_review": True,
        }
        environment = {
            "name": "npm",
            "can_admins_bypass": False,
            "protection_rules": [rule],
        }
        for value, expected in [
            (environment, 0),
            (environment | {"can_admins_bypass": True}, 1),
            (
                environment
                | {"protection_rules": [rule | {"prevent_self_review": False}]},
                1,
            ),
            (environment | {"protection_rules": []}, 1),
            (environment | {"name": "staging"}, 1),
        ]:
            with self.subTest(value=value):
                result = subprocess.run(
                    [sys.executable, script, "approval", "npm"],
                    input=json.dumps(value),
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, expected, result.stderr)

    def test_pypi_requires_complete_unchanged_file_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = [f"taunicorn-0.1.11-{i}.whl" for i in range(4)] + [
                "taunicorn-0.1.11.tar.gz"
            ]
            rows = []
            for name in names:
                (root / name).write_bytes(name.encode())
                rows.append(
                    {
                        "filename": name,
                        "digests": {
                            "sha256": hashlib.sha256(name.encode()).hexdigest()
                        },
                    }
                )
            self.assertFalse(release_checks.pypi_matches(root, {"urls": rows[:-1]}))
            self.assertTrue(release_checks.pypi_matches(root, {"urls": rows}))
            for name in names:
                (root / f"{name}.publish.attestation").write_text(
                    "{}", encoding="utf-8"
                )
            self.assertTrue(release_checks.pypi_matches(root, {"urls": rows}))
            for name in ("unexpected.txt", "unrelated.whl.publish.attestation"):
                unexpected = root / name
                unexpected.touch()
                with (
                    self.subTest(name=name),
                    self.assertRaisesRegex(ValueError, "Unexpected staged PyPI entry"),
                ):
                    release_checks.pypi_matches(root, {"urls": rows})
                unexpected.unlink()
            with self.assertRaisesRegex(ValueError, "filename or digest differs"):
                release_checks.pypi_matches(root, {"urls": [*rows, rows[0]]})
            rows[0]["digests"]["sha256"] = "f" * 64
            with self.assertRaisesRegex(ValueError, "digest differs"):
                release_checks.pypi_matches(root, {"urls": rows})

    def test_npm_rejects_a_different_tarball(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "taunicorn-1.0.0.tgz"
            archive.write_bytes(b"staged tarball")
            integrity = (
                "sha512-"
                + base64.b64encode(hashlib.sha512(b"staged tarball").digest()).decode()
            )
            self.assertTrue(
                release_checks.npm_matches(archive, {"dist": {"integrity": integrity}})
            )
            archive.write_bytes(b"changed tarball")
            with self.assertRaisesRegex(ValueError, "integrity differs"):
                release_checks.npm_matches(archive, {"dist": {"integrity": integrity}})


if __name__ == "__main__":
    unittest.main()
