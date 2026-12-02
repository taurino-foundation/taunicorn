"""Write detached CycloneDX 1.5 and SPDX 2.3 inventories for a built archive."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
import tempfile
import zipfile
from datetime import datetime, timezone
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from uuid import uuid4

import tomllib
from js_pack import TARGETS as JS_TARGETS
from js_pack import verify_archive as verify_npm_archive
from sbom_schema import validate, validators

PYTHON = Path("crates/taunicorn-python/Cargo.toml")
JS = Path("crates/taunicorn-javascript/Cargo.toml")
NATIVE = re.compile(r"\.(?:node|pyd|dll|dylib|so(?:\.[\d.]+)?|a|lib)$", re.IGNORECASE)
ROOT = Path(__file__).resolve().parents[2]
LICENSES = ("LICENSE-MIT", "LICENSE-APACHE-2.0")


def archive_files(archive, license_dir):
    license_names = (
        LICENSES if archive.suffix == ".crate" else (*LICENSES, "LICENSE.spdx")
    )
    crlf = bytes((13, 10))
    expected = {
        f"{license_dir}/{name}": (ROOT / name).read_bytes().replace(crlf, b"\n")
        for name in license_names
    }
    files = {}

    def add(name, stream):
        with stream:
            if (
                name in files
                or PurePosixPath(name).as_posix() != name
                or name.startswith("/")
                or "\\" in name
                or ":" in name
                or ".." in name.split("/")
            ):
                raise ValueError(f"Invalid or duplicate archive file: {name}")
            sha1 = hashlib.sha1(usedforsecurity=False)
            sha256 = hashlib.sha256()
            if name in expected:
                data = stream.read(len(expected[name]) * 2 + 1)
                if data.replace(crlf, b"\n") != expected.pop(name):
                    raise ValueError(f"Project license bytes differ: {name}")
                sha1.update(data)
                sha256.update(data)
            else:
                for data in iter(lambda: stream.read(64 * 1024), b""):
                    sha1.update(data)
                    sha256.update(data)
            files[name] = (sha1.hexdigest(), sha256.hexdigest())

    if archive.suffix == ".whl":
        with zipfile.ZipFile(archive) as z:
            for entry in z.infolist():
                if not entry.is_dir():
                    if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                        raise ValueError(
                            f"Unexpected archive symlink: {entry.filename}"
                        )
                    add(entry.filename, z.open(entry))
    else:
        with tarfile.open(archive, "r:gz") as tar:
            for entry in tar:
                if entry.isfile():
                    add(entry.name, tar.extractfile(entry))
                elif not entry.isdir():
                    raise ValueError(f"Unexpected archive member type: {entry.name}")
    if expected:
        raise ValueError(
            f"Missing project license files: {', '.join(sorted(expected))}"
        )
    return files


def component(ecosystem, name, version, license):
    if not name or not version:
        raise ValueError("Missing component identity")
    c: dict = {
        "type": "library",
        "name": name,
        "version": version,
        "purl": f"pkg:{ecosystem}/{name}@{version}",
    }
    # Preserve verbatim manifest declarations, including non-SPDX npm spellings.
    if license:
        c["licenses"] = [{"license": {"name": license}}]
    else:
        c["description"] = "License not declared in the inspected metadata."
    return c


def cargo(manifest, target):
    package = tomllib.loads(manifest.read_text(encoding="utf-8"))["package"]["name"]
    lines = subprocess.check_output(
        [
            "cargo",
            "tree",
            "--color",
            "never",
            "--locked",
            "--manifest-path",
            manifest,
            "-p",
            package,
            "--target",
            target,
            "--edges",
            "normal,build",
            "--prefix",
            "none",
            "--format",
            "{p}|{l}",
        ],
        encoding="utf-8",
    )
    crates = {}
    for line in lines.splitlines():
        identity, license = line.removesuffix(" (*)").split("|")
        name, version, *_ = identity.split()
        crates[name, version.removeprefix("v")] = license
    return crates


def verify_embedded(wheel, binding, crates, *, locked=None):
    [path] = [
        n
        for n in wheel.namelist()
        if re.fullmatch(r"[^/]+\.dist-info/sboms/[^/]+\.cyclonedx\.json", n)
    ]
    bom = json.loads(wheel.read(path))
    root = bom["metadata"]["component"]
    if (
        bom["bomFormat"] != "CycloneDX"
        or root["name"] != binding
        or (binding, root["version"]) not in crates
    ):
        raise ValueError("Wrong embedded wheel SBOM root")
    entries = {(c["name"], c["version"]): c for c in [root, *bom["components"]]}
    if locked is not None and (unlocked := entries.keys() - locked):
        raise ValueError(f"Wheel SBOM contains an unlocked package: {sorted(unlocked)}")
    for key, license in crates.items():
        if key not in entries:
            raise ValueError(f"Missing embedded wheel SBOM component: {key}")
        declared = {
            item.get("expression")
            or item.get("license", {}).get("id")
            or item.get("license", {}).get("name")
            for item in entries[key].get("licenses", [])
        }
        if license and license.replace("/", " OR ") not in declared:
            raise ValueError(
                f"Embedded wheel SBOM license mismatch: {key}: "
                f"Cargo declares {license!r}, wheel declares {sorted(map(repr, declared))}"
            )


def python_runtime():
    bom = json.loads(
        subprocess.check_output(
            [
                "uv",
                "export",
                "--locked",
                "--no-dev",
                "--no-emit-project",
                "--format",
                "cyclonedx1.5",
                "--quiet",
            ]
        )
    )
    locked = {
        (p["name"], p.get("version")): p
        for p in tomllib.loads(Path("uv.lock").read_text(encoding="utf-8"))["package"]
    }
    for entry in bom["components"]:
        name, version = entry["name"], entry["version"]
        package = locked[name, version]
        wheel = package["wheels"][0]
        with urlopen(wheel["url"], timeout=60) as response:
            data = response.read()
        if "sha256:" + hashlib.sha256(data).hexdigest() != wheel["hash"]:
            raise ValueError(f"Locked wheel checksum mismatch: {name}")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            [path] = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
            meta = BytesParser().parsebytes(z.read(path))
        if (meta["Name"].lower(), meta["Version"]) != (name, version):
            raise ValueError(f"Wrong locked wheel metadata: {name}")
        c = component(
            "pypi", name, version, meta["License-Expression"] or meta["License"]
        )
        c["description"] = "External runtime resolution (not bundled): " + " or ".join(
            package.get("resolution-markers", ["all"])
        )
        yield c


def locked_ids(path):
    return {
        tuple(p.get(k) for k in ("name", "version", "source", "checksum"))
        for p in tomllib.loads(path.read_text(encoding="utf-8"))["package"]
    }


def verify_python_metadata(metadata):
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.utils import canonicalize_name

    if SpecifierSet(metadata.get("Requires-Python", "")) != SpecifierSet(">=3.10"):
        raise ValueError("Taunicorn distribution requires Requires-Python >=3.10")
    requirements = [Requirement(r) for r in metadata.get_all("Requires-Dist", [])]
    matches = [r for r in requirements if canonicalize_name(r.name) == "msgpack"]
    if len(matches) != 1 or matches[0] != Requirement("msgpack>=1.2.3,<2"):
        raise ValueError(
            "Taunicorn distribution requires unconditional msgpack>=1.2.3,<2"
        )


def inventory(archive, target):
    crates, components = {}, []
    targets_by_crate = {}
    if archive.suffix == ".whl":
        if not target:
            raise ValueError("Wheel requires its build target")
        with zipfile.ZipFile(archive) as z:
            [path] = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
            license_dir = path.rsplit("/", 1)[0] + "/licenses"
            meta = BytesParser().parsebytes(z.read(path))
            verify_python_metadata(meta)
            subject = component(
                "pypi",
                meta["Name"],
                meta["Version"],
                meta["License-Expression"] or meta["License"],
            )
            crates = cargo(PYTHON, target)
            locked = {
                (name, version)
                for name, version, _, _ in locked_ids(Path("Cargo.lock"))
            }
            verify_embedded(z, "taunicorn-python", crates, locked=locked)
            names = z.namelist()
            if not any(
                n.startswith("taunicorn/_taunicorn.") and NATIVE.search(n)
                for n in names
            ):
                raise ValueError("Missing native wheel extension")
        files = archive_files(archive, license_dir)
        components.extend(python_runtime())
    elif archive.suffix == ".tgz":
        if target:
            raise ValueError("The universal npm archive always covers all npm targets")
        meta = verify_npm_archive(archive)
        subject = component("npm", meta["name"], meta["version"], meta["license"])
        files = archive_files(archive, "package")
        for triple in JS_TARGETS.values():
            for key, license in cargo(JS, triple).items():
                crates[key] = license
                targets_by_crate.setdefault(key, []).append(triple)
    else:
        suffix = ".crate" if archive.suffix == ".crate" else ".tar.gz"
        if not archive.name.endswith(suffix):
            raise ValueError(f"Unsupported archive: {archive}")
        files = archive_files(archive, archive.name.removesuffix(suffix))
        with tarfile.open(archive, "r:gz") as tar:
            if archive.suffix == ".crate" or archive.name.endswith(".tar.gz"):
                with tempfile.TemporaryDirectory() as tmp:
                    if not all(m.isfile() or m.isdir() for m in tar):
                        raise ValueError("Unexpected source archive member type")
                    tar.extractall(tmp, filter="data")
                    [root] = Path(tmp).iterdir()
                    manifest = root / "Cargo.toml"
                    if archive.suffix == ".crate":
                        pkg = tomllib.loads(manifest.read_text(encoding="utf-8"))[
                            "package"
                        ]
                        subject = component(
                            "cargo", pkg["name"], pkg["version"], pkg["license"]
                        )
                    else:
                        meta = BytesParser().parsebytes(
                            (root / "PKG-INFO").read_bytes()
                        )
                        verify_python_metadata(meta)
                        subject = component(
                            "pypi",
                            meta["Name"],
                            meta["Version"],
                            meta["License-Expression"] or meta["License"],
                        )
                        manifest = root / PYTHON
                        # Maturin drops unrelated workspace members but ships the workspace lock.
                        lock = root / "Cargo.lock"
                        original = locked_ids(lock)
                        subprocess.run(
                            ["cargo", "tree", "--manifest-path", manifest],
                            stdout=subprocess.DEVNULL,
                            check=True,
                        )
                        if not locked_ids(lock) <= original:
                            raise ValueError(
                                "Pruning sdist workspace changed a locked package"
                            )
                        components.extend(python_runtime())
                    crates = cargo(manifest, "all")
            else:
                raise ValueError(f"Unsupported archive: {archive}")
    for (name, version), license in sorted(crates.items()):
        c = component("cargo", name, version, license)
        if targets := targets_by_crate.get((name, version)):
            c["properties"] = [
                {"name": "taunicorn:cargo-target", "value": ",".join(targets)}
            ]
        if c["purl"] != subject["purl"]:
            components.append(c)
    for name, (_, digest) in files.items():
        entry = {
            "type": "file",
            "name": name,
            "hashes": [{"alg": "SHA-256", "content": digest}],
        }
        if NATIVE.search(name):
            entry["description"] = "Native archive member; linkage not inferred."
        components.append(entry)
    return subject, components, files


def spdx_document(archive, subject, components, files, digest, commit, timestamp):
    from packaging.licenses import (
        InvalidLicenseExpression,
        canonicalize_license_expression,
    )

    def package(entry, identifier):
        result = {
            "SPDXID": identifier,
            "name": entry["name"],
            "versionInfo": entry["version"],
            "downloadLocation": "NOASSERTION",
            "filesAnalyzed": False,
            "licenseDeclared": "NOASSERTION",
            "licenseConcluded": "NOASSERTION",
            "copyrightText": "NOASSERTION",
            "externalRefs": [
                {
                    "referenceCategory": "PACKAGE-MANAGER",
                    "referenceType": "purl",
                    "referenceLocator": entry["purl"],
                }
            ],
        }
        if declared := entry.get("licenses"):
            raw = declared[0]["license"]["name"]
            try:
                expression = canonicalize_license_expression(raw)
            except InvalidLicenseExpression:
                expression = ""
            if expression and "LicenseRef-" not in expression:
                result["licenseDeclared"] = expression
            else:
                result["licenseComments"] = f"Producer declaration: {raw}"
        if description := entry.get("description"):
            result["comment"] = description
        return result

    root = package(subject, "SPDXRef-Archive")
    root.update(
        filesAnalyzed=True,
        packageFileName=archive.name,
        checksums=[{"algorithm": "SHA256", "checksumValue": digest}],
        licenseInfoFromFiles=["NOASSERTION"],
        packageVerificationCode={
            "packageVerificationCodeValue": hashlib.sha1(
                "".join(sorted(value[0] for value in files.values())).encode("ascii"),
                usedforsecurity=False,
            ).hexdigest()
        },
    )
    packages = [root]
    for i, entry in enumerate(components):
        if entry["type"] != "file":
            packages.append(package(entry, f"SPDXRef-Resolved-{i}"))
    entries = []
    relationships = [
        {
            "spdxElementId": "SPDXRef-DOCUMENT",
            "relationshipType": "DESCRIBES",
            "relatedSpdxElement": root["SPDXID"],
        }
    ]
    for i, (name, (sha1, sha256)) in enumerate(sorted(files.items())):
        identifier = f"SPDXRef-File-{i}"
        entries.append(
            {
                "SPDXID": identifier,
                "fileName": f"./{name}",
                "checksums": [
                    {"algorithm": "SHA1", "checksumValue": sha1},
                    {"algorithm": "SHA256", "checksumValue": sha256},
                ],
                "licenseConcluded": "NOASSERTION",
                "licenseInfoInFiles": ["NOASSERTION"],
                "copyrightText": "NOASSERTION",
            }
        )
        relationships.append(
            {
                "spdxElementId": root["SPDXID"],
                "relationshipType": "CONTAINS",
                "relatedSpdxElement": identifier,
            }
        )
    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": archive.name,
        "documentNamespace": f"https://spdx.org/spdxdocs/taunicorn-{uuid4()}",
        "creationInfo": {
            "creators": ["Tool: taunicorn-release-sbom"],
            "created": timestamp,
        },
        "packages": packages,
        "files": entries,
        "relationships": relationships,
        "comment": f"Checkout HEAD: {commit}. Resolved packages are candidates, not proof of linkage.",
    }


def seal_digest(archive):
    with archive.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_pair(output, archive):
    paths = [output / f"{archive.name}.{ext}" for ext in ("cdx.json", "spdx.json")]
    if not all(path.is_file() and not path.is_symlink() for path in paths):
        raise ValueError(f"Expected both detached SBOMs for {archive.name}")
    cdx, spdx = [json.loads(path.read_bytes()) for path in paths]
    [subject] = [
        relation["relatedSpdxElement"]
        for relation in spdx["relationships"]
        if relation["spdxElementId"] == "SPDXRef-DOCUMENT"
        and relation["relationshipType"] == "DESCRIBES"
    ]
    [root] = [entry for entry in spdx["packages"] if entry["SPDXID"] == subject]
    digest = seal_digest(archive)
    metadata = {p["name"]: p["value"] for p in cdx["metadata"]["properties"]}
    if (
        (cdx["bomFormat"], cdx["specVersion"], spdx["spdxVersion"])
        != ("CycloneDX", "1.5", "SPDX-2.3")
        or root["packageFileName"] != archive.name
        or metadata["taunicorn:archive"] != archive.name
        or cdx["metadata"]["component"]["hashes"]
        != [{"alg": "SHA-256", "content": digest}]
        or root["checksums"] != [{"algorithm": "SHA256", "checksumValue": digest}]
    ):
        raise ValueError(
            f"Detached SBOM evidence does not match the staged archive: {archive.name}"
        )
    print(f"Verified detached SBOM subjects for {archive.name} sha256={digest}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--target")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Check existing sidecar subjects without resolving dependencies",
    )
    parser.add_argument(
        "--schemas", type=Path, help="Use local pinned schemas instead of downloading"
    )
    args = parser.parse_args()
    archive = args.archive
    if args.verify:
        if args.target or args.validate or args.schemas:
            parser.error("--verify cannot be combined with inventory options")
        verify_pair(args.output, archive)
        return
    subject, components, files = inventory(archive, args.target)
    digest = seal_digest(archive)
    subject["hashes"] = [{"alg": "SHA-256", "content": digest}]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    props = {
        "archive": archive.name,
        "commit": commit,
        "cargo-target": args.target
        or (",".join(JS_TARGETS.values()) if archive.suffix == ".tgz" else "all"),
        "coverage": "Resolved normal/build crates, not proof of linkage. No OS/toolchain, JS dev tools or opaque vendored/static libraries inferred.",
    }
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": subject,
            "timestamp": timestamp,
            "properties": [
                {"name": "taunicorn:" + k, "value": v} for k, v in props.items()
            ],
        },
        "components": components,
    }
    spdx = spdx_document(archive, subject, components, files, digest, commit, timestamp)
    documents = {"cdx.json": bom, "spdx.json": spdx}
    if args.validate or args.schemas:
        for validator, document in zip(
            validators(args.schemas), documents.values(), strict=True
        ):
            validate(validator, document)
        print(f"Validated CycloneDX and SPDX for {archive.name} sha256={digest}")
    args.output.mkdir(parents=True, exist_ok=True)
    for suffix, document in documents.items():
        with (args.output / f"{archive.name}.{suffix}").open(
            "x", encoding="utf-8"
        ) as stream:
            json.dump(document, stream, indent=2, ensure_ascii=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
