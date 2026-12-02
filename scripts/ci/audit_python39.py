"""Verify the historical Python 3.9 marker and PyPI advisories without installing msgpack."""

import json
import sys
from importlib.util import find_spec
from pathlib import Path

from audit_python import pypi_advisories

if __name__ == "__main__":
    if sys.version_info[:2] != (3, 9):
        raise SystemExit("The historical audit must execute on Python 3.9")
    if find_spec("msgpack") is not None:
        raise SystemExit("The historical audit must not install msgpack")

    from packaging.requirements import Requirement

    fixture = Path(__file__).with_name("requirements-python39-audit.txt")
    requirements = [
        Requirement(line.split(" --hash=", 1)[0])
        for line in fixture.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    ]
    selected = [r for r in requirements if r.marker is None or r.marker.evaluate()]
    if len(selected) != 1 or (selected[0].name, str(selected[0].specifier)) != (
        "msgpack",
        "==1.1.2",
    ):
        raise SystemExit(
            "Python 3.9 did not select the expected historical msgpack release"
        )
    [dependency] = selected
    version = str(dependency.specifier).removeprefix("==")
    ids = pypi_advisories(dependency.name, version)
    expected = {"CVE-2026-57585", "CVE-2026-114613"}
    if not expected <= ids:
        raise SystemExit(
            "The audit did not report both historical msgpack CVEs on Python 3.9"
        )
    print(
        json.dumps(
            {
                "python": sys.version.split()[0],
                "name": dependency.name,
                "version": version,
                "installed": False,
                "advisories": sorted(ids),
            },
            indent=2,
        )
    )
