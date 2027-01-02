# Taunicorn 2.0.0 · project acceptance

**Decision: partially complete. Public release blocked.** Evidence date: 2027-01-02. The installed npm package is named `taunicorn` on every tested host. These tests use private, host-specific archives. They do not prove that the package can be installed from the public registry.

## Revision and scope

- Repository: [taurino-foundation/taunicorn](https://github.com/taurino-foundation/taunicorn), branch `release/taunicorn-2.0.0-acceptance`. The GitHub owner is not an npm scope.
- Final tested implementation: [056113d9ccbc3091a56a4b1fb4df8033628d60ea](https://github.com/taurino-foundation/taunicorn/commit/056113d9ccbc3091a56a4b1fb4df8033628d60ea), tree `3f40fe359df8dca37bb208ab9264ce92f7698c28`. [Native checks 53271283689](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689) passed on 2027-01-02, including the FreeBSD package checks. **Release remains blocked:** the new FreeBSD scan and both Mac scans flagged native files. No package was uploaded.
- The documentation commit recording that run is separate. To identify its exact SHA and its own [push run](https://github.com/taurino-foundation/taunicorn/actions/workflows/ci.yml?query=branch%3Arelease%2Ftaunicorn-2.0.0-acceptance), use the commands below from this checkout. Do not assign the implementation run to the evidence commit.
- **Review outcome:** the [initial review](#independent-review-and-clean-checkout--2027-01-02) required changes. The [follow-up](#independent-follow-up-and-fresh-build-at-056113d) confirmed the two fixes. The [distribution decision](#acceptance-boundaries) is separate.
- Base and observed upstream `main`: `c78ae3f651dc3fe736530cc261fcf05926c10e54`. The [handover](../../HANDOVER.md) includes the command to compare the funding file, three issue templates, Dependabot config and logo. The comparison returned no differences. The [original material](../../docs/GENERATORS.md) is inventoried separately.
- No PR for this branch was returned by `gh pr list --state all --head release/taunicorn-2.0.0-acceptance`. No merge, `v2.0.0` or `2.0.0` tag, GitHub release or registry upload was made in this assessment.

```sh
evidence=$(git log -1 --format=%H -- audit/reports/FINAL_PROJECT_ACCEPTANCE.md)
git show -s --format='%H %T %P %s' "$evidence"
git diff --name-status 056113d9ccbc3091a56a4b1fb4df8033628d60ea "$evidence"
gh run list --repo taurino-foundation/taunicorn --workflow ci.yml --event push --commit "$evidence" --json headSha,databaseId,url,createdAt,conclusion
```

## Post-review hosted results

[Native checks 53271283689](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689) ran on push, 2027-01-02 08:18:33–08:29:28 UTC. First attempt: **7/7 passed**. The job logs confirm that each target checked the crate, sdist, wheel and npm tarball, loaded ESM and CommonJS from the installed tarball, exercised the installed wheel and passed Python/Node, Python/Rust and Node/Rust IPC in both directions. Each target reported `private-npm`. Additional scanner flags are listed below.

| Target and execution | Job | Additional path flags |
| --- | --- | --- |
| Windows x64, native | [164972271470](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271470) | None reported |
| Windows ARM64, native | [164972271479](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271479) | None reported |
| Ubuntu x64 GNU, native | [164972271543](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271543) | None reported |
| macOS Intel, native | [164972271550](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271550) | `npm-local-path` |
| macOS Apple Silicon, native | [164972271414](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271414) | `npm-local-path`, `wheel-local-path` |
| FreeBSD 14.4 x64, VM | [164972271521](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271521) | `npm-local-path`, `wheel-local-path` |

- **FreeBSD:** Maturin 1.17.3 built the real `taunicorn-2.0.0-cp39-abi3-freebsd_14_4_release_amd64.whl` via the sdist workflow. The log records processed wheel SHA-256 `451c347d19f383c6a042f93179ab614e4516b9b1c3b697800f2ff372bbd7a7cc`. Both archive checks passed at 08:24:34 UTC, then installation, ABI and IPC passed at 08:24:35. The additional path findings are new evidence, not proof of a new leak.
- **Other five hosts:** each reported eight JS tests, 16 Python passes with two skips, 64 example pairs, eight rejected endpoints and eight accept deadlines. [Supply-chain job 164972271287](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271287) passed the three Cargo lock scans, uv and Yarn audits.
- **Upload boundary:** this push skipped strict staging and upload on all five regular jobs. The guest has no upload step. `gh api repos/taurino-foundation/taunicorn/actions/runs/53271283689/artifacts --jq .total_count` returned `0`. No suspect bytes were retained for independent classification. A local GitHub CLI ZIP-cache error was resolved by reading the individual job logs through `gh api repos/taurino-foundation/taunicorn/actions/jobs/JOB_ID/logs`; the workflow itself did not need a retry.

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
| `python -I -m unittest discover -s tests -p 'test_*.py'`, `python -I tests/test_ci.py`, `actionlint .github/workflows/*.yml` | `4301e9b`: 61 infrastructure tests passed, including five policy tests. `056113d`: 68 passed, including seven policy tests. The FreeBSD lock regression failed before the workflow change and passed afterwards. These tests are separate from execution in the FreeBSD VM. |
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

`python -I scripts/release.py readiness` rejected the candidate: [authorization, provenance and redistribution checks](../../.changes/blockers.json) are open and [the manifest](../../package.json) is private. The strict archive command in [the packaging guide](../../docs/ARTIFACTS.md) returned `integrity-ok private-npm` with exit 1. The [earlier Windows tarball at `1774537`](../evidence/windows-1774537.json) has SHA-256 `ed3882744a0288411b90a9243b775588d6b74a789b53ece64e11f3b7609d258d`. The [fresh build at `056113d`](#independent-follow-up-and-fresh-build-at-056113d) has a different digest.

The Actions API returned zero retained archives for `53237887443`, `53249276631`, `53260547256` and `53271283689`. Each platform tested its own build. None verified a single six-binary npm tarball on all six hosts. A local installation does not satisfy the [public install and integrity check](../../RELEASING.md).

## Security, rights and audit evidence

- `python -I -B tests/test_artifacts.py -q` passed 32 tests on Windows at `4b67e6c`. The [ELF regression](../../tests/test_artifacts.py) from `1774537` exercises npm and wheel inputs: OSABI 3 is accepted only for Linux x64 and 9 only for FreeBSD x64. Both accept the generic value 0. Unknown targets and 7- and 19-byte prefixes are rejected. This checks selected header fields, not complete ELF validity or runtime compatibility. A separate static review of the OSABI and release-note changes found no issues. Its input matches `git diff --no-ext-diff --no-textconv -U10 02ccb296a0e48e9bef3a19bb724d72fd3ae6fc90 634260c6936c0964541fca7a0622b96d3d2d8ce4` (SHA-256 `0d485861a4fd217022d13462fbf7a9eef0a6fe24facb3ec62d7b09f4f362c55a`). The first tree was an intermediate index snapshot, not a published revision. All three changelog digests match the [archived plan](../../.changes/archive/2.0.0/plan.json).

- [Supply chain job 164902541342](https://github.com/taurino-foundation/taunicorn/actions/runs/53249276631/job/164902541342) checked three Cargo lockfiles (61, 25 and 25 entries) against 1,729 advisories. The locked uv audit found no known vulnerability or adverse status in 18 packages. Yarn's recursive audit reported no suggestions. These checks do not exclude unknown vulnerabilities. [Security evidence](../../SECURITY_AUDIT.md) records tool limitations, dependency drift, CI permissions and missing CodeQL setup.
- [Supply-chain job 164938330344](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330344) repeated all three Cargo checks, the 18-package uv audit and recursive Yarn audit successfully. These checks cover project dependencies, not every bootstrap or system package.
- Gitleaks with `--log-opts='--all HEAD --full-history -m' --redact=100` reported no findings in 44 commits at `28d567a` or 46 commits at `056113d`. Separate scans of the documentation diff and audit evidence found no matches. The macOS and FreeBSD binary path flags remain unresolved, not confirmed disclosures. Distinct-account denial tests and the low-level OS review are not complete. [Private reporting](../../SECURITY.md) was disabled; no monitored alternative was independently demonstrated.
- The [Cargo register](../cargo-license-inputs.json) covers 58 registry sources. The [CycloneDX inventory](../evidence/windows-1774537.cdx.json) covers 63 components; the embedded wheel SBOM has 40. They are different scopes, not additive. The [licence checklist](../../COMPLIANCE_AUDIT.md) distinguishes `MIT OR Apache-2.0` for eligible code from other rights. Final linked inputs, notices, both licence paths, signed provenance and per-distribution SBOM approval remain open.
- The [EU/German matrix](../EU_DE_MATRIX.md) records 12 questions with eight required fields each: one GREEN, nine YELLOW, one RED and one NOT APPLICABLE. The red item is the private reporting channel. The matrix separates technical controls from operating policy and legal review of roles and data flows. It is not a certification.

## Independent review and clean checkout · 2027-01-02

**Initial decision at `4301e9b`: changes required.** The independent reviewer examined `c78ae3f651dc3fe736530cc261fcf05926c10e54..4301e9bd03b4a9ade2cb0f437da5ed78b9aebb41` (nine commits, 232 changed files). The review covered history and protected files, logs of all seven jobs in run `53260547256`, local archive and installed file comparisons, IPC, dependency and licence evidence, the EU/DE matrix and release gates. It was not limited to the FreeBSD patch. The reviewer re-ran consumer checks against existing builds, not a second independent build. The branch on GitHub still pointed to `28d567a` at review time. Do not attribute its hosted results to `4301e9b`.

| Finding at `4301e9b` | Reproduction and consequence |
| --- | --- |
| Manual staging could upload flagged archives | The manual callers selected a bundle without requesting strict inspection. In a disposable npm fixture with a build-path marker, the local scanner returned 0 and `ok: true` with `private-npm` and `npm-local-path`. The strict scanner returned 1 for the same files. No upload or disclosure was demonstrated. |
| The inspector rejected the actual FreeBSD wheel | With simulated `freebsd` on amd64, the old inspector accepted `freebsd_14_4_amd64` but rejected `freebsd_14_4_release_amd64` as `wheel-tag`. With `freebsd14` it returned `unsupported-host` for both. Job `164938330891` installed the latter release wheel but did not run the general archive checks. |

**Windows x64 rehearsal at `4301e9bd03b4a9ade2cb0f437da5ed78b9aebb41`.** A fresh local clone passed `git fsck`, the protected-file comparison and the candidate check. `python -I scripts/build_dist.py --out target/check` produced the following unsigned test inputs. All four SHA-256 values were checked against this checkout's inventory. They are not the earlier controlled pair or a public release.

| Format | SHA-256 |
| --- | --- |
| Rust crate | `5417b241e837d3f57760da4d4efec108449fb8c08c4dd168765d41ffc8eef5be` |
| Python sdist | `4c93704f3ab62dc1f4466550db89607e611347677aa7ee6164dfd13f1cbb4849` |
| Processed wheel | `c58ab87f9f5d5d0d96825873395db47082f8f33f0d54da1c339e023575ecfaa5` |
| Single-host npm tarball | `c2b6b5067004e55e43809e7bef18b58eaa55d05d423f56c0f3acdd32804e9679` |

`tests/packages.py` passed in the producing checkout. An independent consumer directory loaded both module formats, CPython 3.14.7 passed `tests/abi_smoke.py`, and `tests/contract.py` passed all three language pairs in both directions with a Rust peer built against the unpacked crate. The checkout's CPython 3.15.3 environment passed 61 infrastructure tests, 16 binding tests with two Unix-only skips, stubtest, strict mypy and 64 ordered example pairs, eight endpoint rejections and eight accept deadlines. Both Rust test modes passed, as did eight Node tests, formatting, Clippy, Ruff, JavaScript lint and TypeScript checks. The strict archive check still rejected `private-npm`; `scripts/release.py readiness` returned 1. No macOS distribution bytes were available for independent inspection.

### Regression checks after review

- **Manual staging:** [CI](../../.github/workflows/ci.yml) now requires a successful [strict rescan](../../docs/ARTIFACTS.md#reproduce-the-staging-check-without-uploading) in the uploading job. [Archive tests](../../tests/test_artifacts.py) exercise path flags, missing or altered evidence, changed archives, private npm and revision checks. [Workflow tests](../../tests/test_ci.py) cover the staging condition and FreeBSD steps. Rechecking the actual Windows archives above reproduced both original inventory files byte for byte. Strict verification returned 1 for `private-npm` with matching evidence, `revision-mismatch` with the wrong SHA and `inventory-mismatch` with the older inventory. No manual upload was attempted.
- **FreeBSD:** The [inspector](../../scripts/artifacts.py) and [package checker](../../tests/packages.py) recognize `freebsd` and numeric major-version suffixes. The wheel check accepts the observed `freebsd_14_4_release_amd64` tag as well as the numeric format and still requires matching wheel metadata. Windows fixtures are not a FreeBSD runtime test.
- **Windows x64, before commit:** `python -I -B -m unittest discover -s tests -p 'test_*.py' -q` passed 68 tests, including 37 archive, seven workflow and five wheel-path tests. Rust workspace and all-feature tests, formatting and Clippy passed. Using the unchanged runtime builds from `4301e9b`, the rerun passed 16 Python tests with two Unix-only skips, eight Node tests, stubtest, strict mypy and all three bidirectional IPC pairs. These are regression checks, not a new binary build.

### Independent follow-up and fresh build at `056113d`

The independent follow-up marked **both findings addressed**. It covered the five changed files, not a second review of the entire branch or a release authorization. Its input matches `git diff --no-ext-diff --no-textconv -U10 4301e9b..056113d` (SHA-256 `8c2dac1ac8f5ff180b2cc0edef2b03c339175cd6f1773da40a27df4ce0850951`). The [hosted results](#post-review-hosted-results) supply the FreeBSD execution evidence that the static review could not provide.

A fresh Windows x64 clone of `056113d9ccbc3091a56a4b1fb4df8033628d60ea` passed `git fsck --full --no-dangling`, the protected-file comparison and the candidate check. `python -I scripts/build_dist.py --out target/check` used `SOURCE_DATE_EPOCH` from `git log -1 --format=%ct` and `_LINK_=/Brepro`. The archive checks passed. The [staging command](../../docs/ARTIFACTS.md#reproduce-the-staging-check-without-uploading) matched the crate revision and both inventories, then returned 1 with `ok: false` and `private-npm` as the sole blocker. This is the expected refusal, not a release pass.

| Windows x64 file at `056113d` | SHA-256 |
| --- | --- |
| `taunicorn-2.0.0.crate` | `8842aa8d4cf5c3091082bee4156093f3c2424bfd382387ad2dd41ea3f3e46c2d` |
| `taunicorn-2.0.0.tar.gz` | `af3ec4f8836b42d18bc63a7c4402818d439cd50aef0c0786e0c23380ecdc6dfa` |
| `taunicorn-2.0.0-cp39-abi3-win_amd64.whl` | `273f7c906c9ae9b2a5c55be7f88ed975d765e86b667af36096500261c7500edc` |
| `taunicorn-2.0.0.tgz` | `c2b6b5067004e55e43809e7bef18b58eaa55d05d423f56c0f3acdd32804e9679` |
| `inventory.json` | `d424196cb80fe90b847e77fd29b4eac77e3c7481224e45a6296b09b39e277d41` |
| `inventory.json.cdx.json` | `ad554f586858476fbc2a7d097560348af7d040392fd61b4550801892f2c8f03a` |

An external Node 24.22.3 consumer installed the tarball offline with an empty cache and scripts disabled. `npm ls --depth=0` showed `taunicorn@2.0.0`; ESM, CommonJS and the separate installed TypeScript checks passed. A standalone Rust peer linked the unpacked crate with `cargo build --locked --offline --release --bin taunicorn-peer`. The same wheel installed in isolated CPython 3.14.7 and 3.15.3 environments. Both passed the ABI smoke test and all three bidirectional IPC pairs with the external consumers.

The byte comparison matched all 11 npm files in the external installation, all 17 files in the unpacked crate and 12 installed wheel files. It excluded the installation-specific `RECORD`. The npm tarball was byte-identical to the one at `4301e9b`; the other archives had different digests. That comparison is not a same-revision reproducibility test.

The fresh checkout passed 68 infrastructure tests, 16 Python tests with two Unix-only skips, eight Node tests, both Rust test modes, lint, type and documentation checks. Examples passed 64 pairs, eight endpoint refusals and eight accept deadlines. The quick benchmark exercised 16 cases, not a new performance baseline. Git status remained clean.

## Acceptance boundaries

**Verified within scope:** baseline and six protected files, candidate identity, installed host packages and tests above, hosted CI, independent branch review and correction review, archive checks, audit preparation and [maintenance handover](../../HANDOVER.md).

**Not accepted:** distribution and public npm installation. The [blocking controls](../../REMEDIATION_PLAN.md) remain in force: unresolved Mac and FreeBSD path flags, no verified combined npm tarball, missing package authorization, distinct-account and private reporting checks, third-party rights, reproducibility and signed provenance. The two independent reviews are not a legal or distribution sign-off.

**Operational limits:** same-account local byte streams, not message framing, encryption or shared memory. The [runtime contract](../../docs/API.md) and [threat model](../../THREAT_MODEL.md) apply. The [non-blocking list](../../docs/release/NON_BLOCKING_IMPROVEMENTS.md) does not add release conditions.