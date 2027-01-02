# Validate the artifacts consumers receive

Start with a clean committed checkout. `python -I scripts/build_dist.py --out target/check` requires a new output directory and no existing Node add-on. It verifies the Yarn checksum, installs the lock, checks uv, packages the Rust crate, builds the host add-on, packs npm without lifecycle scripts and runs `uv build` to create the sdist and a wheel built from that sdist. The original Python outputs stay in `raw/`. `scripts/wheel_paths.py` rewrites approved local package IDs in the wheel SBOM and rebuilds RECORD. `dist/` contains exactly one artifact per format.

The inspector checks paths, duplicate names, sizes, source payloads, native target, metadata and checksums. `tests/packages.py` compares the actual license and typing bytes. `inventory.json` and `inventory.json.cdx.json` are local evidence, not a signed attestation. Run `python -I scripts/artifacts.py target/check/dist --report target/strict.json --strict` with a fresh report path to show release blockers. Local integrity success and release readiness are different results.

The native path scan is a heuristic, not a guarantee that a binary contains no private data. For ordinary and extended Windows UNC paths with an ASCII host, it checks the first UTF-16LE share character as a complete code unit. Its low byte alone can resemble a control character or slash. Run `python -I -B tests/test_artifacts.py -v` to check that strict mode reports `npm-local-path` and `wheel-local-path` for the Unicode fixtures but accepts the named-pipe literals. Do not copy matched private paths into logs.

After the [development build](../DEVELOPMENT.md), install the actual npm tarball for an independent consumer. Use an empty target directory, not a workspace symlink:

```sh
mkdir -p target/consumer
printf '%s\n' '{"name":"taunicorn-consumer","private":true}' > target/consumer/package.json
npm install --prefix target/consumer --offline --ignore-scripts --no-audit --no-fund target/check/dist/*.tgz
cp tests/contract.cjs tests/contract.json tests/peer.mjs target/consumer/
cp tests/typescript/index.ts target/consumer/index.mts
cp tests/typescript/commonjs.cts target/consumer/
node .yarn/releases/yarn-4.18.1.cjs tsc --ignoreConfig --strict --noEmit --target es2023 --module nodenext --types node target/consumer/index.mts target/consumer/commonjs.cts
peer=target/examples-rust/debug/taunicorn-peer
if test -f "$peer.exe"; then peer="$peer.exe"; fi
uv run --no-sync python -I tests/contract.py target/consumer "$peer"
```

For ABI checks, install the **same wheel** in a fresh virtual environment per Python version with `uv pip install --no-index --no-deps --python PATH_TO_PYTHON WHEEL_PATH` and run that interpreter with `-I tests/abi_smoke.py`. For Rust, extract the reviewed `.crate` in an empty directory and build a standalone consumer with `taunicorn = { path = "../taunicorn-2.0.0", version = "=2.0.0" }`. Do not rename the dependency. Never publish host-specific test tarballs as a universal package.
