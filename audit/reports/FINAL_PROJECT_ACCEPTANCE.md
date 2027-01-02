# Taunicorn 2.0.0 · project acceptance

**Decision: partially complete. Public release blocked.** Evidence date: 2027-01-02. The installed npm package is named `taunicorn` on every tested host. These tests use private, host-specific archives. They do not prove that the package can be installed from the public registry.

## Revision and scope

- Repository: [taurino-foundation/taunicorn](https://github.com/taurino-foundation/taunicorn), branch `release/taunicorn-2.0.0-acceptance`. The GitHub owner is not an npm scope.
- Tested source commit: `28d567a0e6749c1a34644bd576cc77f24ad7d24a`, tree `3c2ee9e2642be979b3ceab3a7dc5422a1f9263d4`. [Native checks 53260547256](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256) passed on 2027-01-02. The evidence commit is separate: identify it with `git log -1 --format=%H -- audit/reports/FINAL_PROJECT_ACCEPTANCE.md` and check `git rev-parse HEAD` before reproducing results.
- Base and observed upstream `main`: `c78ae3f651dc3fe736530cc261fcf05926c10e54`. The [handover](../../HANDOVER.md) includes the command to compare the funding file, three issue templates, Dependabot config and logo. The comparison returned no differences. The [original material](../../docs/GENERATORS.md) is inventoried separately.
- No PR for this branch was returned by `gh pr list --state all --head release/taunicorn-2.0.0-acceptance`. No merge, `v2.0.0` or `2.0.0` tag, GitHub release or registry upload was made in this assessment.

## Hosted builds and failures

[Native checks](../../.github/workflows/ci.yml) ran on GitHub Actions. Use `gh run view RUN_ID --json headSha,createdAt,conclusion,jobs` and `gh run view RUN_ID --job JOB_ID --log` from this repository. A successful job in local-test mode is not a successful strict distribution check.

| Started on 2027-01-02 (UTC) | Run and source | Outcome |
| --- | --- | --- |
| 02:05:29 | [53233474292](https://github.com/taurino-foundation/taunicorn/actions/runs/53233474292) · `1774537` | Failed. macOS socket admission and a script mode check failed. The follow-up isolated the socket directory and restored the executable bit rather than relaxing the checks. |
| 02:47:39 | [53237887443](https://github.com/taurino-foundation/taunicorn/actions/runs/53237887443) · `0e9ffc3944bfc6aa33b9288e98c3ef1aac0ff15c` | Passed on all six targets. FreeBSD used staged extensions, not an installed wheel. |
| 04:38:43 | [53249276631](https://github.com/taurino-foundation/taunicorn/actions/runs/53249276631) · `4b67e6c` | Failed overall. Five native jobs and the supply-chain job passed. The FreeBSD guest passed the installed npm checks, then stopped at the Python backend version check. |
| 06:31:31 | [53260547256](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256) · `28d567a0e6749c1a34644bd576cc77f24ad7d24a` | Passed on the first attempt. All six platform jobs and the supply-chain job succeeded. The run completed by 06:38:47 UTC. The artifacts API returned zero archives. |

### Platform matrix · run 53260547256

| OS and architecture | Execution and job | Verified result and limit |
| --- | --- | --- |
| Windows x64 | Native MSVC [164938330736](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330736) and separate local Windows 11 tests | Installed packages and IPC passed. Windows 10 not tested separately. |
| Windows 11 ARM64 | Native MSVC [164938330585](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330585) | Installed packages and IPC passed. |
| Ubuntu x64 GNU | Native Linux [164938330661](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330661) | Installed packages and IPC passed. No musl or ARM64 claim. |
| macOS Intel | Native x64 [164938330731](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330731) | Runtime passed. Scanner flagged the npm binary. |
| macOS Apple Silicon | Native ARM64 [164938330780](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330780) | Runtime passed. Scanner flagged the npm and wheel binaries. |
| FreeBSD 14.4 x64 | Native toolchain in [VM job 164938330891](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330891) | CPython 3.11 source contracts, npm ESM/CommonJS, installed CPython 3.12 wheel, sync/async and three bidirectional IPC pairs passed. No full example matrix or strict package scan here. |
| Ubuntu 26.04 x64 under WSL2 | Separate local run with Windows-cross-linked debug binaries | Three contract repeats passed, plus 64 ordered example pairs, eight rejected endpoints and eight idle deadlines. Not evidence of native Linux or Windows packaging. |

Each of the five non-FreeBSD hosted platform jobs reported eight JavaScript tests passed, 16 Python tests passed with two platform skips, successful ESM and CommonJS imports, all three bidirectional IPC pairs, 64 example pairs, eight rejected endpoints and eight accept deadlines. See [runtime coverage](../../COMPATIBILITY.md) for toolchain and ABI limits. The earlier WSL timeout occurred while waiting ten seconds for Node to announce readiness, before IPC. It did not recur at the original deadline. The [40 startup samples](../evidence/wsl-ready-ms.json) are not IPC latencies and do not establish the original cause.

**macOS socket directory.** The `ls -ldne` output in jobs `164902541712` and `164902541767` showed `drwx------` for the fresh directory under `/private/var`. Both jobs passed the owner and mode check. The Apple Silicon home directory showed a `deny delete` ACL entry; the Intel home listing did not. This does not establish a common cause for every earlier failure. The runtime-directory change does not address embedded paths in packaged binaries.

**WSL diagnostics.** The first batch passed but warned about `sys.prefix` and `sys.exec_prefix` when the interpreter path contained `../isolated`. The absolute interpreter path with `-I -W error` passed all three language pairs and all 64 examples again, with eight invalid endpoints rejected. A separate host policy warning about nested virtualization did not stop either test.

**FreeBSD verification.** [Job 164902541630](https://github.com/taurino-foundation/taunicorn/actions/runs/53249276631/job/164902541630) installed Maturin 1.17.1 from `pkg`. The successful replacement job verified the compiler host, built Maturin 1.17.3 from the source pinned by SHA-256 in `uv.lock`, built the project sdist, then built `taunicorn-2.0.0-cp39-abi3-freebsd_14_4_release_amd64.whl`. The unsigned wheel processing preserved 40 components and 41 dependency records. The processed wheel SHA-256 in the log was `d7549649c558355695a2cf7465660cb1ddcf6216170e5f8088a2d858fc866afc`. The clean environment installed it offline and passed the ABI and IPC checks at 06:37:41 UTC. This was not a signed build or an independently reproduced digest.

**Separate preflight.** The policy test rejected both the old workflow and an intermediate version that prepended `target/tools/bin` to `PATH`, then passed with the direct `target/tools/bin/maturin` invocation. Two independent static reviews of the corrected diff found no security or logic errors. A WSL probe reproduced `No module named pip` with the intermediate path and verified interpreter selection after the correction. It was not the FreeBSD build. The Maturin source specifies minimum versions for `setuptools` and `setuptools-rust`; its bootstrap environment is not fully locked. See [troubleshooting](../../TROUBLESHOOTING.md).

## Reproduction and installed consumers

Use [development instructions](../../DEVELOPMENT.md) in a clean checkout and the [consumer procedure](../../docs/ARTIFACTS.md). The following results refer to the indicated inputs, not to an unsigned future release.

| Check | Result |
| --- | --- |
| `python -I scripts/release.py candidate` and `verify-yarn` | Archived notes, synchronized manifests, locks, changelogs and vendored Yarn hash matched. The disposable patch preview did not change version 2.0.0. |
| `cargo fmt --all --check`, `cargo test --workspace --locked`, `cargo test --locked -p taunicorn --all-features`, `cargo clippy --workspace --locked --all-features --all-targets -- -D warnings` | Windows x64, Rust 1.101.0: both Rust test modes passed 14 unit tests, one lifecycle test and one doctest. Formatting and Clippy passed. |
| `python -I -m unittest discover -s tests -p 'test_*.py'`, `python -I tests/test_ci.py`, `actionlint .github/workflows/*.yml` | 61 infrastructure tests passed, including five policy tests. The new FreeBSD lock regression failed before the workflow change and passed afterwards. The policy checks are separate from the FreeBSD execution in job `164938330891`. |
| `python -I -m pytest -q -ra`, `python -I -m mypy.stubtest taunicorn _taunicorn`, Ruff and strict mypy | Windows binding tests: 16 passed, two Unix-only skips. No stub drift in two modules. Lint and four strict typing inputs passed. |
| `python -I scripts/build_dist.py --out target/check`, `python -I tests/packages.py target/check/dist` | At `17745372aa29a2118200eb7ca8ca098027c92e4d` the four Windows x64 archives passed content checks, including licence texts, Python typing markers and JS declarations. The hosted jobs above rebuilt the wheel from its sdist. |
| `node .yarn/releases/yarn-4.18.1.cjs lint`, `typecheck` and `test`; `npm pack --dry-run --ignore-scripts` | The Windows build at `1774537` passed lint, TypeScript and eight JavaScript tests. The dry run listed 11 files including one Windows add-on. |

**Clean installation check.** The [recorded Windows digests](../evidence/windows-1774537.json) were checked before use. A new Rust peer linked the extracted `.crate` with `cargo build --offline --release --locked --bin taunicorn-peer`. A fresh CPython 3.14.9 environment installed the wheel with `uv --offline --no-cache pip install --no-index --no-deps`. [ABI smoke](../../tests/abi_smoke.py) passed both sync and async. An external Node 24.22.3 consumer with a new cache, no inherited npm configuration and no install scripts used `npm install --offline --ignore-scripts --no-audit --no-fund` on `taunicorn-2.0.0.tgz`. `npm ls --depth=0` showed only `taunicorn@2.0.0`. The [installed probe](../../tests/installed.mjs) verified real module paths and class identity for both `import` and `require`. `python -I tests/contract.py CONSUMER PEER` then passed Python/Node, Python/Rust and Node/Rust with the roles reversed in each pair.

**Archive recheck.** An attempt to run `tests/packages.py` from a source-only checkout against another checkout's archives failed at the native add-on comparison (`FileNotFoundError`). The same checker passed in each original `1774537` build directory, where both the archive and its corresponding `.node` file were present. Neither result substitutes for building a new revision.

**Benchmark prerequisites.** An earlier 60-test run skipped two cases because that environment lacked an installed wheel. Both `Benchmark.test_gate_measures_interpreter_not_venv_launcher` and `Benchmark.test_quick_python_matrix` from `tests/test_benchmark.py` passed on rerun against the installed 2.0.0 wheel on CPython 3.14.9. The quick matrix covered sync and async at 64 and 131072 bytes. This is a functional check, not a new performance baseline.

**Reproducibility.** The two ordinary Windows builds differed in the npm and wheel archives. Two more builds with `SOURCE_DATE_EPOCH` and MSVC `_LINK_=/Brepro` yielded identical hashes for the crate, sdist, wheel, npm archive and both inventory files at `1774537`. This does not certify other hosts or commits. The first combined run exited 1 after the first build: `git status --porcelain` found untracked NAPI-RS transaction files after a cleanup conflict. The second build ran separately and the comparison exited 0. Neither checkout had tracked changes. The second checkout later contained an untracked copy of `tests/installed.mjs` matching `4b67e6c`. No transaction residue or test copy appeared in any of the four distributions. The two raw wheels differed in their SBOM and RECORD contents, not `_taunicorn.pyd`; the matching wheel hashes refer to the processed, unsigned outputs in `dist/`.

The [measurement tables](../../docs/MEASUREMENTS.md) matched both historical input digests and all 16 rows. Do not mix the two baselines or extrapolate them to other hosts.

**Earlier Windows preflight (separate build).** Tree `02ccb296a0e48e9bef3a19bb724d72fd3ae6fc90` passed the optimized Node build and eight JavaScript tests. The offline CommonJS consumer resolved its own installation. All 11 installed files matched their inputs byte for byte. This preflight archive had SHA-256 `6d5e3eddcc861088c476d768e0ed6f3a7f4296d5f026ff1ca4250cab779cebb5`, not the digest of the controlled pair above. Both packages used the same name and version; neither was uploaded.

## npm decision

The only package name is **`taunicorn`**. The intended [npm page](https://www.npmjs.com/package/taunicorn) is not evidence of publication. Anonymous requests for the [name](https://registry.npmjs.org/taunicorn) and [version](https://registry.npmjs.org/taunicorn/2.0.0) returned HTTP 404. `npm whoami` succeeded after an earlier authentication failure; it did not establish ownership. No publication time or public installation can be reported.

`python -I scripts/release.py readiness` rejected the candidate: [authorization, provenance and redistribution checks](../../.changes/blockers.json) are open and [the manifest](../../package.json) is private. The strict archive command in [the packaging guide](../../docs/ARTIFACTS.md) returned `integrity-ok private-npm` with exit 1. The tested Windows tarball has SHA-256 `ed3882744a0288411b90a9243b775588d6b74a789b53ece64e11f3b7609d258d`. No single distribution containing all six reviewed native inputs passed on all six hosts. The Actions API returned zero retained archives for `53237887443`, `53249276631` and `53260547256`. Each job installed only its own host build, so none of these runs verified a single six-binary npm tarball. A [public install and integrity check](../../RELEASING.md) is therefore not satisfied by the local installation.

## Security, rights and audit evidence

- `python -I -B tests/test_artifacts.py -q` passed 32 tests on Windows at `4b67e6c`. The [ELF regression](../../tests/test_artifacts.py) from `1774537` exercises npm and wheel inputs: OSABI 3 is accepted only for Linux x64 and 9 only for FreeBSD x64. Both accept the generic value 0. Unknown targets and 7- and 19-byte prefixes are rejected. This checks selected header fields, not complete ELF validity or runtime compatibility. A separate static review of the OSABI and release-note changes found no issues. Its input matches `git diff --no-ext-diff --no-textconv -U10 02ccb296a0e48e9bef3a19bb724d72fd3ae6fc90 634260c6936c0964541fca7a0622b96d3d2d8ce4` (SHA-256 `0d485861a4fd217022d13462fbf7a9eef0a6fe24facb3ec62d7b09f4f362c55a`). The first tree was an intermediate index snapshot, not a published revision. All three changelog digests match the [archived plan](../../.changes/archive/2.0.0/plan.json).

- [Supply chain job 164902541342](https://github.com/taurino-foundation/taunicorn/actions/runs/53249276631/job/164902541342) checked three Cargo lockfiles (61, 25 and 25 entries) against 1,729 advisories. The locked uv audit found no known vulnerability or adverse status in 18 packages. Yarn's recursive audit reported no suggestions. These checks do not exclude unknown vulnerabilities. [Security evidence](../../SECURITY_AUDIT.md) records tool limitations, dependency drift, CI permissions and missing CodeQL setup.
- [Supply-chain job 164938330344](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330344) repeated all three Cargo checks, the 18-package uv audit and recursive Yarn audit successfully. These checks cover project dependencies, not every bootstrap or system package.
- Gitleaks with `--log-opts='--all HEAD --full-history -m' --redact=100` reported no findings in 44 commits at `28d567a`, the working diff and the audit evidence scanned separately. The macOS path flags remain unresolved, not confirmed disclosures. Distinct-account denial tests and the low-level OS review are not complete. [Private reporting](../../SECURITY.md) was disabled; no monitored alternative was independently demonstrated.
- The [Cargo register](../cargo-license-inputs.json) covers 58 registry sources. The [CycloneDX inventory](../evidence/windows-1774537.cdx.json) covers 63 components; the embedded wheel SBOM has 40. They are different scopes, not additive. The [licence checklist](../../COMPLIANCE_AUDIT.md) distinguishes `MIT OR Apache-2.0` for eligible code from other rights. Final linked inputs, notices, both licence paths, signed provenance and per-distribution SBOM approval remain open.
- The [EU/German matrix](../EU_DE_MATRIX.md) records 12 questions with eight required fields each: one GREEN, nine YELLOW, one RED and one NOT APPLICABLE. The red item is the private reporting channel. The matrix separates technical controls from operating policy and legal review of roles and data flows. It is not a certification.

## Acceptance boundaries

**Verified within scope:** preservation of the baseline and protected files, candidate identity, host builds and tests as specified above, actual CI execution, inspection of local archives, audit preparation and the [maintenance handover](../../HANDOVER.md).

**Not accepted:** full release qualification, unrestricted distribution, public npm installation and independent sign-off. The [blocking controls](../../REMEDIATION_PLAN.md) remain in force. A review of a CI patch is not independent review of the complete branch and the exact installed artifacts.

**Operational limits:** same-account local byte streams, not message framing, encryption or shared memory. The [runtime contract](../../docs/API.md) and [threat model](../../THREAT_MODEL.md) apply. The [non-blocking list](../../docs/release/NON_BLOCKING_IMPROVEMENTS.md) does not add release conditions.