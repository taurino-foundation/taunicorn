"""Exercise the complete npm archive boundary with a real npm pack."""

import io
import json
import shutil
import tarfile
import tempfile
import unittest
from pathlib import Path

from artifacts import MANIFEST, seal
from js_pack import pack, verify_bundle

REPO = Path(__file__).resolve().parents[2]
ENTRY = Path("javascript/taunicorn")
ABIS = ("linux-x64-gnu", "win32-x64-msvc", "darwin-x64", "darwin-arm64")


def native_fixture(root):
    for abi in ABIS:
        directory = root / f"native-{abi}"
        directory.mkdir(parents=True)
        (directory / f"taunicorn.{abi}.node").write_bytes(abi.encode())
        if abi == "linux-x64-gnu":
            (directory / "index.d.ts").write_text("export declare const Client: unknown;\n")
        seal(directory)


def member_bytes(tar, name):
    with tar.extractfile(name) as file:
        return file.read()


class JsPackTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.builds = self.root / "builds"
        self.output = self.root / "dist"
        native_fixture(self.builds)

    def test_one_archive_contains_four_original_binaries_and_uses_only_bundled_files(self):
        archive = pack(self.builds, self.output)
        version = json.loads((REPO / "package.json").read_bytes())["version"]
        self.assertEqual(archive.name, f"taunicorn-{version}.tgz")
        self.assertEqual(verify_bundle(self.output), archive)
        self.assertEqual(sorted(p.name for p in self.output.iterdir()), [MANIFEST, archive.name])
        with tarfile.open(archive) as tar:
            prefix = f"package/{ENTRY.as_posix()}/"
            self.assertEqual(
                {p for p in tar.getnames() if p.endswith(".node")},
                {f"{prefix}taunicorn.{abi}.node" for abi in ABIS},
            )
            for abi in ABIS:
                self.assertEqual(member_bytes(tar, f"{prefix}taunicorn.{abi}.node"), abi.encode())
            meta = json.loads(member_bytes(tar, "package/package.json"))
            self.assertEqual(meta["name"], "taunicorn")
            self.assertNotIn("optionalDependencies", meta)
            self.assertNotIn("scripts", meta)
            self.assertNotIn("private", meta)
            for entry in ("index.cjs", "index.js"):
                self.assertEqual(member_bytes(tar, prefix + entry), (REPO / ENTRY / entry).read_bytes())
            self.assertEqual(
                member_bytes(tar, prefix + "index.d.ts"),
                (self.builds / "native-linux-x64-gnu/index.d.ts").read_bytes(),
            )
            self.assertEqual(
                member_bytes(tar, prefix + "index.d.cts"),
                member_bytes(tar, prefix + "index.d.ts"),
            )

    def test_missing_platform_is_not_packable(self):
        shutil.rmtree(self.builds / "native-darwin-arm64")
        with self.assertRaisesRegex(ValueError, "platform artifacts"):
            pack(self.builds, self.output)
        self.assertFalse(self.output.exists())

    def test_wrong_binary_name_is_rejected_even_with_valid_checksums(self):
        windows = self.builds / "native-win32-x64-msvc"
        (windows / "taunicorn.win32-x64-msvc.node").rename(windows / "taunicorn.win32-arm64-msvc.node")
        (windows / MANIFEST).unlink()
        seal(windows)
        with self.assertRaisesRegex(ValueError, "native-win32-x64-msvc"):
            pack(self.builds, self.output)
        self.assertFalse(self.output.exists())

    def test_resealed_archive_cannot_omit_a_platform_or_duplicate_an_entry(self):
        archive = pack(self.builds, self.output)
        with tarfile.open(archive) as tar:
            entries = [(m, member_bytes(tar, m.name)) for m in tar.getmembers()]
        for variant in ([x for x in entries if not x[0].name.endswith("darwin-arm64.node")], [*entries, entries[0]]):
            with self.subTest(entries=len(variant)):
                with tarfile.open(archive, "w:gz") as tar:
                    for member, data in variant:
                        tar.addfile(member, io.BytesIO(data))
                (self.output / MANIFEST).unlink()
                seal(self.output)
                with self.assertRaisesRegex(ValueError, "tarball members"):
                    verify_bundle(self.output)


if __name__ == "__main__":
    unittest.main()
