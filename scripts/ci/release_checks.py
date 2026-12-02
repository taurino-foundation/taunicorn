"""Read-only checks for independent approval and registry byte identity."""

import base64
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REGISTRIES = {
    "pypi": "https://pypi.org/pypi/taunicorn/{version}/json",
    "npm": "https://registry.npmjs.org/taunicorn/{version}",
}


def require_approval(name, environment):
    if (
        environment.get("name") != name
        or environment.get("can_admins_bypass") is not False
        or not any(
            rule.get("type") == "required_reviewers"
            and rule.get("reviewers")
            and rule.get("prevent_self_review") is True
            for rule in environment.get("protection_rules", [])
        )
    ):
        raise ValueError(
            f"{name} requires independent reviewers, no self-review and no admin bypass"
        )


def registry_version(ecosystem, version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?", version):
        raise ValueError("Invalid release version")
    req = Request(
        REGISTRIES[ecosystem].format(version=version),
        headers={"Cache-Control": "no-cache"},
    )
    try:
        with urlopen(req, timeout=15) as response:
            data = json.load(response)
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    identity = data["info"] if ecosystem == "pypi" else data
    if (identity["name"], identity["version"]) != ("taunicorn", version):
        raise ValueError(
            "Registry metadata does not identify the requested Taunicorn version"
        )
    return data


def pypi_matches(directory, remote):
    entries = list(directory.iterdir())
    paths = [p for p in entries if p.suffix == ".whl" or p.name.endswith(".tar.gz")]
    if (
        len(paths) != 5
        or sum(path.suffix == ".whl" for path in paths) != 4
        or sum(path.name.endswith(".tar.gz") for path in paths) != 1
    ):
        raise ValueError("Expected the four staged wheels and source archive")
    allowed = {
        name
        for path in paths
        for name in (path.name, f"{path.name}.publish.attestation")
    }
    for entry in entries:
        if entry.name not in allowed or entry.is_symlink() or not entry.is_file():
            raise ValueError(f"Unexpected staged PyPI entry: {entry.name}")
    expected = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    files = remote["urls"]
    observed = {f["filename"]: f["digests"]["sha256"] for f in files}
    if len(observed) != len(files) or any(
        expected.get(n) != h for n, h in observed.items()
    ):
        raise ValueError(
            "Published PyPI filename or digest differs from the staged files"
        )
    return observed == expected


def npm_matches(archive, remote):
    digest = base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode(
        "ascii"
    )
    if remote["dist"]["integrity"] != f"sha512-{digest}":
        raise ValueError(
            "Published npm tarball integrity differs from the staged archive"
        )
    return True


def main():
    mode, name, *paths = sys.argv[1:]
    if mode == "approval":
        require_approval(name, json.load(sys.stdin))
        print(f"Independent approval configured for {name}")
        return
    if not paths:
        if registry_version(mode, name) is not None:
            raise ValueError(f"{mode} version {name} already exists; do not reuse it")
        print(f"{mode} version {name} is not published")
        return
    [path] = map(Path, paths)
    matches = pypi_matches if mode == "pypi" else npm_matches
    for attempt in range(12):
        remote = registry_version(mode, name)
        if remote is not None and matches(path, remote):
            print(f"Published {mode} version {name} matches the staged bytes")
            return
        if attempt < 11:
            time.sleep(5)
    raise ValueError(
        "Registry has not confirmed the sealed release; inspect it before retrying"
    )


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError) as err:
        raise SystemExit(str(err)) from err
