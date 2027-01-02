# Compatibility and evidence

Version 2.0.0 is a source candidate. The following jobs ran on 2027-01-02 at `0e9ffc3944bfc6aa33b9288e98c3ef1aac0ff15c` in [Native checks 53237887443](https://github.com/taurino-foundation/taunicorn/actions/runs/53237887443). A successful native test is not a support guarantee or permission to publish.

| Target | Transport | Evidence for this migration |
| --- | --- | --- |
| `x86_64-pc-windows-msvc` | Named pipes | Windows runner, job `164866066616`; separate local Windows 11 tests. Windows 10 not separately tested. |
| `x86_64-unknown-linux-gnu` | Unix sockets | Ubuntu runner, job `164866066440`, native Linux build and installation. Separate WSL tests used cross-linked debug binaries. |
| `aarch64-apple-darwin` | Unix sockets | Apple Silicon, job `164866066407`; scanner flagged the wheel and npm native files. |
| `x86_64-unknown-freebsd` | Unix sockets | FreeBSD 14.4 guest, job `164866066219`; Rust tests, release build and cross-language calls with manually staged extensions in this run. |
| `aarch64-pc-windows-msvc` | Named pipes | Windows 11 ARM64 runner, job `164866066558`, native tools and modules. |
| `x86_64-apple-darwin` | Unix sockets | Intel runner, job `164866066657`; scanner flagged the npm native file. |

The five Windows, Linux and macOS jobs verified the compiler host, built the crate, installed the wheel rebuilt from the sdist and a host-specific npm tarball, ran typed consumers, bidirectional contracts, 64 example pairs, eight idle deadlines, eight invalid endpoints and a quick benchmark. Node reported 24.24.0. These are local-package tests, not registry installs. Path findings are unresolved heuristic matches, not established disclosures. See [security evidence](SECURITY_AUDIT.md).

### Post-review archive and installation checks · 2027-01-02

[Native checks 53271283689](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689) at `056113d9ccbc3091a56a4b1fb4df8033628d60ea` passed all seven jobs. All six targets checked crate, npm, sdist and wheel, loaded both npm module formats, tested the installed wheel and passed all three bidirectional IPC pairs. [FreeBSD VM job 164972271521](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689/job/164972271521) now exercised the general archive checks on the actual `cp39-abi3-freebsd_14_4_release_amd64` wheel. This is local integrity evidence, not a strict pass. The scanner flagged the npm binary on both Mac architectures and FreeBSD, plus the wheel binary on Apple Silicon and FreeBSD. See [the decision and job IDs](audit/reports/FINAL_PROJECT_ACCEPTANCE.md#post-review-hosted-results).

### Installed-package results · 2027-01-02

[Native checks 53260547256](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256) at `28d567a0e6749c1a34644bd576cc77f24ad7d24a` passed all seven jobs. All six targets loaded the host-specific npm tarball through both module systems, installed a wheel built from the project sdist, exercised synchronous and asynchronous calls and passed the three bidirectional IPC contracts. See the [job matrix](audit/reports/FINAL_PROJECT_ACCEPTANCE.md) for individual logs and limits. The five non-FreeBSD jobs also ran the full example matrix.

[FreeBSD 14.4 x64 job 164938330891](https://github.com/taurino-foundation/taunicorn/actions/runs/53260547256/job/164938330891) ran inside a VM. The CPython 3.11 source check used staged extensions. Separately, CPython 3.12 built Maturin 1.17.3 from the pinned source with SBOM support, then built the project wheel and installed it offline into a clean consumer. The ABI smoke test and IPC contracts passed there. This is not a full FreeBSD typing, examples, benchmark or strict archive scan.

### Earlier failure

[Native checks 53249276631](https://github.com/taurino-foundation/taunicorn/actions/runs/53249276631) at `4b67e6c8dbf778bf6fa97e0d838a8ca748f42212` **failed overall**. The supply-chain job and the five Windows, Linux and macOS jobs passed. All six jobs printed `Installed taunicorn@2.0.0: ESM and CommonJS OK` from the external consumer. In [FreeBSD job 164902541630](https://github.com/taurino-foundation/taunicorn/actions/runs/53249276631/job/164902541630), source IPC passed but the system package supplied Maturin 1.17.1 instead of the required 1.17.3. The version check stopped the job before the installed-wheel checks. The npm result does not prove that the wheel works.

See [acceptance status](PROJECT_STATUS.md) for the latest evidence. Linux ARM64, musl and other targets are not enabled. The native loader rejects a missing or unsupported binary. No shared-memory or TCP fallback exists.

## Toolchain versus runtime

- Rust edition 2021, pinned toolchain 1.101.0, Tokio 1.55.1 in the main lock. No lower compiler version has been established. Use MSVC and a Windows SDK, a GNU/Linux C toolchain or the platform SDK on the matching host.
- Build with uv 0.14.0, Maturin 1.17.3 and CPython 3.14. The public package requests Python 3.9 or later and uses PyO3's `abi3-py39` baseline. One Windows x64 wheel passed synchronous and asynchronous round trips on CPython 3.9.25, 3.10.22, 3.11.17, 3.12.15, 3.13.16, 3.14.7 and 3.15.3. On Windows, CPython 3.14.7 and 3.15.3 ran the full Python binding suite, stubtest and strict constructor checks against that same wheel. The other versions in that series ran the ABI smoke test only. A separate clean CPython 3.14.9 environment on Windows x64 installed the [controlled wheel](audit/evidence/windows-1774537.json) offline and passed the ABI smoke test and bidirectional contracts with the independently installed npm archive and a peer built against the extracted crate. Free-threaded builds are unverified. Older interpreter tests are compatibility probes, not a commitment to maintain an upstream runtime after its end of life.
- Node-API 10; `engines.node` is `^22.14.0 || >=23.6.0`. Node 14 is not a supported runtime. The tested toolchain uses Node 24.22.3, Yarn 4.18.1, napi CLI 3.13.0 and TypeScript 7.1.2. TypeScript produces JavaScript; it does not require another native engine.
- Consult the upstream [Python lifecycle](https://devguide.python.org/versions/) and [Node release schedule](https://nodejs.org/en/about/previous-releases) before deploying. In particular, Python 3.9 and 3.10 and Node 14 are legacy lines, not recommended production baselines.

See the [handover](HANDOVER.md) for what actually ran and [troubleshooting](TROUBLESHOOTING.md) for runtime requirements.
