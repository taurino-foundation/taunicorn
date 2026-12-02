"""Check full-lock coverage and reject missing or misidentified advisory responses."""

import unittest

from audit_python import advisory_ids, audit_locked


class PythonAuditTest(unittest.TestCase):
    def test_audits_all_pairs_including_mutually_exclusive_versions(self):
        packages = [
            {
                "name": name,
                "version": version,
                "source": {"registry": "https://pypi.org/simple"},
            }
            for name, version in [
                ("colorama", "0.4.6"),
                ("rpds-py", "0.30.0"),
                ("rpds-py", "2026.9.1"),
            ]
        ]
        packages[1]["resolution-markers"] = ["python_full_version < '3.11'"]
        packages[2]["resolution-markers"] = ["python_full_version >= '3.11'"]
        packages.append({"name": "taunicorn", "source": {"editable": "."}})
        expected = [
            ("colorama", "0.4.6"),
            ("rpds-py", "0.30.0"),
            ("rpds-py", "2026.9.1"),
        ]
        checked = []

        def lookup(name, version):
            checked.append((name, version))
            return {"CVE-0000-0001"} if version == "2026.9.1" else set()

        self.assertEqual(
            audit_locked(packages, lookup),
            [
                {
                    "name": name,
                    "version": version,
                    "advisories": ["CVE-0000-0001"] if version == "2026.9.1" else [],
                }
                for name, version in expected
            ],
        )
        self.assertEqual(checked, expected)
        packages[-1] = {"name": "local", "source": {"directory": "local"}}
        with self.assertRaisesRegex(ValueError, "Unsupported Python package source"):
            audit_locked(packages, lookup)

    def test_advisory_response_is_bound_to_the_requested_release(self):
        document = {
            "info": {"name": "MsgPack", "version": "1.1.2"},
            "vulnerabilities": [
                {"id": "GHSA-fixture", "aliases": ["CVE-0000-0001"], "withdrawn": None},
                {"id": "PYSEC-withdrawn", "aliases": [], "withdrawn": "2026-01-01"},
            ],
        }
        self.assertEqual(
            advisory_ids(document, "msgpack", "1.1.2"),
            {"CVE-0000-0001", "GHSA-fixture"},
        )
        with self.assertRaisesRegex(ValueError, "does not identify"):
            advisory_ids(document, "msgpack", "1.2.4")
        with self.assertRaisesRegex(ValueError, "Missing PyPI advisory list"):
            advisory_ids({"info": document["info"]}, "msgpack", "1.1.2")


if __name__ == "__main__":
    unittest.main()
