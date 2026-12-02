"""Exercise the archive boundary without network access or a native compiler."""

import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from email.parser import Parser
from pathlib import Path
from unittest.mock import patch

import release_sbom
from js_pack import pack
from release_sbom import main
from test_js_pack import native_fixture


class ReleaseSbomTest(unittest.TestCase):
    def test_python_metadata_requires_the_supported_dependency_floors(self):
        content = "Name: taunicorn\nRequires-Python: >=3.10\nRequires-Dist: msgpack>=1.2.3,<2\n"
        verify = release_sbom.verify_python_metadata
        verify(Parser().parsestr(content))
        for old, new in (
            (">=3.10", ">=3.9"),
            ("msgpack>=1.2.3,<2", "msgpack>=1.1.2,<2"),
            ("msgpack>=1.2.3,<2", 'msgpack>=1.2.3,<2; extra == "test"'),
        ):
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, "requires"):
                verify(Parser().parsestr(content.replace(old, new)))

    def test_universal_tarball_covers_every_target_and_hashes_the_packed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native_fixture(root / "builds")
            archive = pack(root / "builds", root / "dist")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            targets = {
                "x86_64-unknown-linux-gnu",
                "x86_64-pc-windows-msvc",
                "x86_64-apple-darwin",
                "aarch64-apple-darwin",
            }
            with (
                patch.object(
                    sys,
                    "argv",
                    ["release_sbom.py", str(root / "reports"), str(archive)],
                ),
                patch(
                    "release_sbom.cargo",
                    side_effect=lambda _, t: {
                        ("shared", "1.0.0"): "Apache-2.0",
                        (t, "2.0.0"): "MIT",
                    },
                ) as cargo,
            ):
                main()
            self.assertEqual(cargo.call_count, 4)
            self.assertEqual({call.args[1] for call in cargo.call_args_list}, targets)
            bom = json.loads(
                (root / "reports" / (archive.name + ".cdx.json")).read_bytes()
            )
            subject = bom["metadata"]["component"]
            self.assertEqual(subject["hashes"], [{"alg": "SHA-256", "content": digest}])
            self.assertEqual(subject["purl"], f"pkg:npm/taunicorn@{subject['version']}")
            properties = {p["name"]: p["value"] for p in bom["metadata"]["properties"]}
            self.assertEqual(
                properties["taunicorn:commit"],
                subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], text=True
                ).strip(),
            )
            measured = {
                c["name"]: c["hashes"][0]["content"]
                for c in bom["components"]
                if c["type"] == "file"
            }
            with tarfile.open(archive) as tar:
                expected_files = {
                    entry.name: hashlib.sha256(
                        tar.extractfile(entry).read()
                    ).hexdigest()
                    for entry in tar
                    if entry.isfile()
                }
            self.assertEqual(measured, expected_files)
            self.assertEqual(sum(name.endswith(".node") for name in measured), 4)
            self.assertEqual(
                set(properties["taunicorn:cargo-target"].split(",")), targets
            )
            crates = [c for c in bom["components"] if c["type"] == "library"]
            self.assertEqual(len(crates), 5)
            self.assertEqual({c["name"] for c in crates}, targets | {"shared"})
            spdx = json.loads(
                (root / "reports" / (archive.name + ".spdx.json")).read_bytes()
            )
            self.assertEqual(spdx["spdxVersion"], "SPDX-2.3")
            release = spdx["packages"][0]
            self.assertEqual(release["packageFileName"], archive.name)
            self.assertIn(
                {"algorithm": "SHA256", "checksumValue": digest}, release["checksums"]
            )
            self.assertEqual(release["licenseDeclared"], "MIT OR Apache-2.0")
            declarations = {
                p["name"]: p["licenseDeclared"] for p in spdx["packages"][1:]
            }
            self.assertEqual(
                declarations, {**dict.fromkeys(targets, "MIT"), "shared": "Apache-2.0"}
            )
            self.assertIn(
                "./package/LICENSE-MIT", {f["fileName"] for f in spdx["files"]}
            )
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), digest)

            verify = [
                sys.executable,
                "-B",
                str(Path(__file__).with_name("release_sbom.py")),
                str(root / "reports"),
                str(archive),
                "--verify",
            ]
            subprocess.run(verify, check=True, capture_output=True)
            report = root / "reports" / f"{archive.name}.spdx.json"
            modified = report.read_text(encoding="utf-8").replace(digest, "0" * 64)
            report.write_text(modified, encoding="utf-8")
            result = subprocess.run(verify, capture_output=True, text=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("does not match the staged archive", result.stderr)
            report.unlink()
            result = subprocess.run(verify, capture_output=True, text=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Expected both detached SBOMs", result.stderr)

    def test_embedded_inventory_must_cover_locked_versions(self):
        from release_sbom import verify_embedded

        with tempfile.TemporaryFile() as stream, zipfile.ZipFile(stream, "w") as wheel:
            wheel.writestr(
                "fixture.dist-info/sboms/native.cyclonedx.json",
                json.dumps(
                    {
                        "bomFormat": "CycloneDX",
                        "metadata": {"component": {"name": "binding", "version": "1"}},
                        "components": [
                            {
                                "name": "dep",
                                "version": "1",
                                "licenses": [{"license": {"id": "MIT"}}],
                            }
                        ],
                    }
                ),
            )
            current = {("binding", "1"): "", ("dep", "1"): "MIT"}
            verify_embedded(wheel, "binding", current)
            with self.assertRaisesRegex(
                ValueError, "Wheel SBOM contains an unlocked package"
            ):
                verify_embedded(
                    wheel, "binding", {("binding", "1"): ""}, locked={("binding", "1")}
                )
            with self.assertRaisesRegex(
                ValueError, r"Missing embedded wheel SBOM component: .*dep.*2"
            ):
                verify_embedded(
                    wheel, "binding", {("binding", "1"): "", ("dep", "2"): "MIT"}
                )
            with self.assertRaisesRegex(
                ValueError, r"license mismatch: .*dep.*1.*Apache-2\.0.*MIT"
            ):
                verify_embedded(
                    wheel, "binding", {("binding", "1"): "", ("dep", "1"): "Apache-2.0"}
                )


if __name__ == "__main__":
    unittest.main()
