"""Audit every exact PyPI registry release in uv.lock without installing packages."""

import json
import re
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


def normalized_name(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def advisory_ids(document, name, version):
    info = document["info"]
    if (normalized_name(info["name"]), info["version"]) != (name, version):
        raise ValueError(f"PyPI metadata does not identify {name}=={version}")
    if "vulnerabilities" not in document:
        raise ValueError(f"Missing PyPI advisory list for {name}=={version}")
    advisories = document["vulnerabilities"]
    if not isinstance(advisories, list):
        raise TypeError(f"Invalid PyPI advisory list for {name}=={version}")
    return {
        identifier
        for row in advisories
        if not row["withdrawn"]
        for identifier in [row["id"], *row["aliases"]]
    }


def pypi_advisories(name, version):
    url = f"https://pypi.org/pypi/{quote(name, safe='')}/{quote(version, safe='')}/json"
    with urlopen(url, timeout=20) as response:
        return advisory_ids(json.load(response), name, version)


def audit_locked(packages, lookup=pypi_advisories):
    pairs = set()
    for package in packages:
        name = normalized_name(package["name"])
        source = package["source"]
        if name == "taunicorn" and source == {"editable": "."}:
            continue
        if source != {"registry": "https://pypi.org/simple"}:
            raise ValueError(f"Unsupported Python package source for {name}")
        pairs.add((name, package["version"]))
    if not pairs:
        raise ValueError("No registry releases found in the Python lock")
    return [
        {"name": name, "version": version, "advisories": sorted(lookup(name, version))}
        for name, version in sorted(pairs)
    ]


if __name__ == "__main__":
    import tomllib

    lock = tomllib.loads(Path("uv.lock").read_text(encoding="utf-8"))
    report = audit_locked(lock["package"])
    print(json.dumps({"dependencies": report}, indent=2))
    raise SystemExit(int(any(row["advisories"] for row in report)))
