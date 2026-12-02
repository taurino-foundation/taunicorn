"""Assemble and verify one npm archive from the sealed native builds."""

import argparse
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from artifacts import MANIFEST, seal, verify

ENTRY = Path("javascript/taunicorn")
TARGETS = {
    "linux-x64-gnu": "x86_64-unknown-linux-gnu",
    "win32-x64-msvc": "x86_64-pc-windows-msvc",
    "darwin-x64": "x86_64-apple-darwin",
    "darwin-arm64": "aarch64-apple-darwin",
}
DECLARATIONS = "linux-x64-gnu"
LICENSES = ("LICENSE-APACHE-2.0", "LICENSE-MIT", "LICENSE.spdx")
DEPENDENCY_FIELDS = (
    "dependencies",
    "optionalDependencies",
    "peerDependencies",
    "bundleDependencies",
    "bundledDependencies",
)


def addon(abi):
    return f"taunicorn.{abi}.node"


def native_files(abi):
    return {addon(abi), "index.d.ts"} if abi == DECLARATIONS else {addon(abi)}


def release_manifest():
    package = json.loads(Path("package.json").read_text(encoding="utf-8"))
    if (
        package["name"] != "taunicorn"
        or package["napi"]["binaryName"] != "taunicorn"
        or sorted(package["napi"]["targets"]) != sorted(TARGETS.values())
        or any(package.get(field) for field in DEPENDENCY_FIELDS)
    ):
        raise ValueError("Unexpected npm package configuration")
    for key in (
        *DEPENDENCY_FIELDS,
        "scripts",
        "devDependencies",
        "ava",
        "lint-staged",
        "packageManager",
        "private",
        "napi",
    ):
        package.pop(key, None)
    names = ("index.cjs", "index.js", "index.d.ts", "index.d.cts", *map(addon, TARGETS))
    package["files"] = sorted([*LICENSES, *((ENTRY / n).as_posix() for n in names)])
    return package


def verify_archive(archive):
    package = release_manifest()
    if archive.name != f"taunicorn-{package['version']}.tgz":
        raise ValueError("Unexpected npm tarball name or version")
    expected = {
        f"package/{name}" for name in [*package["files"], "package.json", "README.md"]
    }
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        if (
            len(members) != len(expected)
            or {member.name for member in members} != expected
            or not all(member.isfile() and member.size > 0 for member in members)
        ):
            raise ValueError("Unexpected or missing npm tarball members")
        manifest = tar.extractfile("package/package.json")
        if manifest is None or json.load(manifest) != package:
            raise ValueError("Unexpected packed npm manifest")
    return package


def verify_bundle(directory):
    verify(directory)
    [archive] = [file for file in directory.iterdir() if file.name != MANIFEST]
    verify_archive(archive)
    return archive


def collect(abi, build, output):
    output.mkdir(parents=True, exist_ok=False)
    for name in native_files(abi):
        shutil.copyfile(build / name, output / name)
    seal(output)


def pack(builds, output):
    directories = {abi: builds / f"native-{abi}" for abi in TARGETS}
    if set(builds.iterdir()) != set(directories.values()):
        raise ValueError("Expected exactly the four platform artifacts")
    for abi, directory in directories.items():
        verify(directory)
        if {p.name for p in directory.iterdir()} != native_files(abi) | {MANIFEST}:
            raise ValueError(f"Unexpected files in {directory.name}")

    package = release_manifest()
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        entry = root / ENTRY
        entry.mkdir(parents=True)
        for name in ("index.cjs", "index.js"):
            shutil.copyfile(ENTRY / name, entry / name)
        for abi, directory in directories.items():
            for name in native_files(abi):
                shutil.copyfile(directory / name, entry / name)
        shutil.copyfile(entry / "index.d.ts", entry / "index.d.cts")
        for name in (*LICENSES, "README.md"):
            shutil.copyfile(name, root / name)
        (root / "package.json").write_text(
            json.dumps(package, indent=2) + "\n", encoding="utf-8"
        )
        result = subprocess.check_output(
            [
                shutil.which("npm") or "npm",
                "pack",
                "--offline",
                "--ignore-scripts",
                "--json",
                "--pack-destination",
                str(output.resolve()),
            ],
            cwd=root,
        )
    [packed] = json.loads(result)
    archive = output / packed["filename"]
    verify_archive(archive)
    seal(output)
    print(archive.name, packed["integrity"])
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    native = commands.add_parser("collect")
    native.add_argument("abi", choices=TARGETS)
    native.add_argument("build", type=Path)
    native.add_argument("output", type=Path)
    bundle = commands.add_parser("pack")
    bundle.add_argument("builds", type=Path)
    bundle.add_argument("output", type=Path)
    commands.add_parser("verify").add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "collect":
        collect(args.abi, args.build, args.output)
    elif args.command == "pack":
        pack(args.builds, args.output)
    else:
        print(verify_bundle(args.directory).as_posix())


if __name__ == "__main__":
    main()
