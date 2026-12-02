"""Install the verified npm archive outside the checkout with an empty cache."""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from js_pack import TARGETS, verify_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("abi", choices=TARGETS)
    parser.add_argument("python", nargs="?")
    parser.add_argument("--types", action="store_true")
    args = parser.parse_args()
    archive = verify_bundle(args.directory.resolve())
    scripts = Path(__file__).resolve().parent
    env = os.environ.copy()
    for key in (
        "NODE_PATH",
        "NODE_OPTIONS",
        "NAPI_RS_NATIVE_LIBRARY_PATH",
        "NAPI_RS_FORCE_WASI",
        "NAPI_RS_WASI_FLAVOR",
    ):
        env.pop(key, None)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "package.json").write_text('{"private":true}', encoding="utf-8")
        shutil.copy(scripts / "js_smoke.mjs", work)
        subprocess.run(
            [
                shutil.which("npm") or "npm",
                "install",
                "--offline",
                "--cache",
                str(work / "cache"),
                "--ignore-scripts",
                "--no-audit",
                "--no-fund",
                str(archive),
            ],
            cwd=work,
            env=env,
            timeout=60,
            check=True,
        )
        subprocess.run(
            ["node", "js_smoke.mjs", args.abi], cwd=work, env=env, timeout=45, check=True
        )
        if args.types:
            tools = Path("node_modules").resolve()
            shutil.copy(scripts / "js_types.mts", work)
            shutil.copy(scripts / "js_types.cts", work)
            subprocess.run(
                [
                    "node", str(tools / "typescript/bin/tsc"), "--noEmit", "--strict",
                    "--module", "node16", "--types", "node", "--typeRoots",
                    str(tools / "@types"), "js_types.mts", "js_types.cts",
                ],
                cwd=work, env=env, timeout=45, check=True,
            )
            print("Installed CommonJS and ESM TypeScript declarations passed")
        if args.python:
            subprocess.run(
                [args.python, "-I", str(scripts / "interop.py")],
                cwd=work,
                env=env,
                timeout=45,
                check=True,
            )
            print("Installed Python wheel / Node TGZ IPC passed")


if __name__ == "__main__":
    main()
