# Validate the artifacts consumers receive

Start with a clean committed checkout. `python -I scripts/build_dist.py --out target/check` requires a new output directory and no existing Node add-on. It verifies the Yarn checksum, installs the lock, checks uv, packages the Rust crate, builds the host add-on, packs npm without lifecycle scripts and runs `uv build` to create the sdist and a wheel built from that sdist. The original Python outputs stay in `raw/`. `scripts/wheel_paths.py` rewrites approved local package IDs in the wheel SBOM and rebuilds RECORD. `dist/` contains exactly one artifact per format.

The inspector checks paths, duplicate names, sizes, source payloads, native target, metadata and checksums. Run `python -I tests/packages.py target/check/dist` in the same checkout that produced the archives. It compares license and typing bytes and the npm binary against the locally built add-on. Pointing a source-only checkout at another build's archives cannot perform that comparison. `inventory.json` and `inventory.json.cdx.json` are local evidence, not a signed attestation. Run `python -I scripts/artifacts.py target/check/dist --report target/strict.json --strict` with a fresh report path to show release blockers. Local integrity success and release readiness are different results.

## Reproduce the staging check without uploading

From the same clean Git checkout that produced `target/check`, use a fresh report filename. In Actions the expected SHA comes from the workflow, never from the archive:

```sh
GITHUB_SHA="$(git rev-parse HEAD)" python -I scripts/artifacts.py target/check/dist --report target/staging-check.json --strict --verify-inventory target/check/inventory.json
```

This rescans all four files, checks the crate revision and compares both the original inventory and its `.cdx.json` companion byte for byte with the regenerated local evidence. A missing or incorrect SHA, missing or different evidence, or any strict blocker stops staging. With the private npm candidate, expect exit 1 and `private-npm` even when the evidence matches. Do not edit the inventory to clear a blocker. The FreeBSD guest uses `target/dist` and `target/inventory.json` and has no upload step.

The native path scan is a heuristic, not a guarantee that a binary contains no private data. For ordinary and extended Windows UNC paths with an ASCII host, it checks the first UTF-16LE share character as a complete code unit. Its low byte alone can resemble a control character or slash. Run `python -I -B tests/test_artifacts.py -v` to check that strict mode reports `npm-local-path` and `wheel-local-path` for the Unicode fixtures but accepts the named-pipe literals. Do not copy matched private paths into logs.

## Windows reproducibility check

In two different clean checkouts of the **same commit**, with the same MSVC, Rust, Python and Node toolchains, use Git Bash and run this instead of the usual build command. Do not mix the output directories. `_LINK_` is for the MSVC linker, not other linkers.

```sh
test -z "$(git status --porcelain)" || exit 1
SOURCE_DATE_EPOCH="$(git log -1 --format=%ct)" _LINK_=/Brepro python -I scripts/build_dist.py --out target/check
sha256sum target/check/dist/* target/check/inventory.json*
git diff --exit-code HEAD
git status --porcelain --untracked-files=all
```

Record any post-build changes separately from the archive comparison. On a NAPI-RS cleanup conflict, preserve the affected checkout and use a fresh one for a retry. Inspect `bindings/javascript/` for `.napi-rs-filesystem-transaction.swp` and `.prepared.tmp` files even if ignored. Never include these in a distribution. Commit `a4d652f` excludes transaction residue from ordinary Git status; this does not repair cleanup.

Compare every hash. At `1774537` the ordinary Windows x64 builds differed in the Node and Python native files (including PE timestamps), wheel SBOM timestamp and serial number, and wheel RECORD. The crate and sdist matched. With the settings above, two new builds matched for all four archives, inventory and CycloneDX output. See [digests](../audit/evidence/windows-1774537.json). This result applies only to those builds, not the raw wheels before processing, a new revision or a different host. Preserve originals; never edit a signed archive to make it match.

The raw Windows `inventory.json` uses CRLF. Git preserves those bytes in the archived snapshot. From the repository root, `sha256sum audit/evidence/windows-1774537.json audit/evidence/windows-1774537.cdx.json` must return `21d78f71438f636e67b8889c32f1022d32b90c559c95fc46350e1a7568e7f140` and `ad554f586858476fbc2a7d097560348af7d040392fd61b4550801892f2c8f03a`, respectively. The second hash is also the inventory's `inventory_sha256` value.

## Installed consumer

After the [development build](../DEVELOPMENT.md), install the actual npm tarball for an independent consumer. Use an empty target directory, not a workspace symlink:

```sh
mkdir target/consumer
printf '%s\n' '{"name":"taunicorn-consumer","private":true}' > target/consumer/package.json
npm install --prefix target/consumer --offline --ignore-scripts --no-audit --no-fund target/check/dist/*.tgz
cp tests/contract.cjs tests/contract.json tests/peer.mjs tests/installed.mjs target/consumer/
node target/consumer/installed.mjs
cp tests/typescript/index.ts target/consumer/index.mts
cp tests/typescript/commonjs.cts target/consumer/
node .yarn/releases/yarn-4.18.1.cjs tsc --ignoreConfig --strict --noEmit --target es2023 --module nodenext --types node target/consumer/index.mts target/consumer/commonjs.cts
peer=target/examples-rust/debug/taunicorn-peer
if test -f "$peer.exe"; then peer="$peer.exe"; fi
uv run --no-sync python -I tests/contract.py target/consumer "$peer"
```

If you already followed the README, start at the `cp tests/contract.cjs` line. The consumer must have its own package manifest. Running the probe directly under `tests/` can resolve the project itself and is expected to fail. The probe checks the actual ESM and CommonJS paths as well as export identity.

For ABI checks, install the **same wheel** in a fresh virtual environment per Python version with `uv pip install --no-index --no-deps --python PATH_TO_PYTHON WHEEL_PATH` and run that interpreter with `-I tests/abi_smoke.py`. For Rust, extract the reviewed `.crate` in an empty directory and build a standalone consumer with `taunicorn = { path = "../taunicorn-2.0.0", version = "=2.0.0" }`. Do not rename the dependency. Never publish host-specific test tarballs as a universal package.
