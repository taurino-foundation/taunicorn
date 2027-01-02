# Compatibility and evidence

Version 2.0.0 is a local candidate. A target in a build script is not a support guarantee.

| Target | Transport | Evidence for this migration |
| --- | --- | --- |
| `x86_64-pc-windows-msvc` | Named pipes | Native Rust, Python and Node, typed consumers, two-process matrix and benchmarks. |
| `x86_64-unknown-linux-gnu` | Unix sockets | Cross-linked debug binaries exercised in Ubuntu 26.04 under WSL. Manually staged extensions, not a Linux distribution build. |
| `aarch64-apple-darwin` | Unix sockets | Rust cross-check only. Native ACL, runtime and packages still need verification. |
| `x86_64-unknown-freebsd` | Unix sockets | Rust cross-check only. Native VM job configured; no claim of execution. |
| `aarch64-pc-windows-msvc` | Named pipes | Rust core and Node crate cross-checked. Runner qualification is separate. |
| `x86_64-apple-darwin` | Unix sockets | Rust core and Node crate cross-checked. Not covered by Apple Silicon runs. |

See [acceptance status](PROJECT_STATUS.md) for the latest evidence. Linux ARM64, musl and other targets are not enabled. The native loader rejects a missing or unsupported binary. No shared-memory or TCP fallback exists.

## Toolchain versus runtime

- Rust edition 2021, pinned toolchain 1.101.0, Tokio 1.55.1 in the main lock. No lower compiler version has been established. Use MSVC and a Windows SDK, a GNU/Linux C toolchain or the platform SDK on the matching host.
- Build with uv 0.14.0, Maturin 1.17.3 and CPython 3.14. The public package requests Python 3.9 or later and uses PyO3's `abi3-py39` baseline. One Windows x64 wheel passed synchronous and asynchronous round trips on CPython 3.9.25, 3.10.22, 3.11.17, 3.12.15, 3.13.16, 3.14.7 and 3.15.3. On Windows, CPython 3.14.7 and 3.15.3 ran the full Python binding suite, stubtest and strict constructor checks against that same wheel. The other versions ran the ABI smoke test only. Free-threaded builds are unverified. Older interpreter tests are compatibility probes, not a commitment to maintain an upstream runtime after its end of life.
- Node-API 10; `engines.node` is `^22.14.0 || >=23.6.0`. Node 14 is not a supported runtime. The tested toolchain uses Node 24.22.3, Yarn 4.18.1, napi CLI 3.13.0 and TypeScript 7.1.2. TypeScript produces JavaScript; it does not require another native engine.
- Consult the upstream [Python lifecycle](https://devguide.python.org/versions/) and [Node release schedule](https://nodejs.org/en/about/previous-releases) before deploying. In particular, Python 3.9 and 3.10 and Node 14 are legacy lines, not recommended production baselines.

See the [handover](HANDOVER.md) for what actually ran and [troubleshooting](TROUBLESHOOTING.md) for runtime requirements.
