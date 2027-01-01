# Developer handover · Taunicorn 2.0.0

**Status: local source candidate; distribution is blocked.** The migration branch `migration/taunicorn-2.0.0` is based on `c78ae3f651dc3fe736530cc261fcf05926c10e54`. Use `git log --oneline c78ae3f..HEAD` for the actual migration commits. The previous history remains available. The [generator and backup inventory](docs/GENERATORS.md) records the inputs. The funding file, three issue-template files, Dependabot configuration and logo are preserved unchanged from that base.

## Where to start

1. Check `git status --short --branch` and `git rev-parse HEAD`. Clone the supplied Git bundle for a source revision, not the working directory. Do not copy caches, `.venv`, `node_modules`, `target` or native extensions from another build.
2. Follow [development](DEVELOPMENT.md) in a clean checkout, then [install the test archives](docs/ARTIFACTS.md). Use [compatibility](COMPATIBILITY.md) for tool versions and [troubleshooting](TROUBLESHOOTING.md) for environment failures. Set `XDG_RUNTIME_DIR` and `umask 077` on Unix. An ordinary local build needs no tokens, publishing environment or private paths. `GITHUB_SHA` is optional measurement metadata. The FreeBSD job selects its interpreter with `PYO3_PYTHON`.
3. Review the [architecture](docs/ARCHITECTURE.md), [trust boundary](THREAT_MODEL.md), [API](docs/API.md) and [examples](docs/EXAMPLES.md). The common contract covers two types, fourteen operations and seven error codes. Keep all language projections synchronized. This is a byte stream, not a message protocol. No user-space encryption or shared-memory transport is provided.
4. Check `python -I scripts/release.py candidate`. The consumed notes and hashes are in `.changes/archive/2.0.0/`. Future releases must go through [the Covector adapter](RELEASING.md). The next patch preview is disposable, not the project version.

## Evidence and limits

Local verification on 2027-01-01 used clean, independent checkouts. Windows tests and the post-review benchmark used Git tree `ecab4d23936ca5770da0d6b905b199f25bf793ab` (temporary commit `1b5052cfae9b33b18212ec6d778cd7e42eeb821a`). The temporary commit identifies build inputs, not a release. The Linux run and full patch preview used tree `b380cc5d058fc28fb1d51fc77b8d9a76446431b0`. The only later differences before the Windows run were a Windows-only admission fix, its Windows-only test and a clarification in `docs/API.md`. Build outputs are not source inputs. Reproduce the checks using [DEVELOPMENT.md](DEVELOPMENT.md) and [the consumer guide](docs/ARTIFACTS.md).

| Scope | Observed result |
| --- | --- |
| Windows x64 | 14 Rust unit tests, one lifecycle test and one doctest passed. The installed wheel passed 16 Python tests with two Unix-only skips on each of CPython 3.14.7 and 3.15.3. Seven Node tests passed, including worker-thread IPC. The infrastructure suite passed 54 tests. |
| Consumer packages | A standalone Cargo consumer linked the extracted crate without renaming it. The installed npm archive passed ESM, CommonJS and TypeScript checks. The wheel built from the sdist passed stubtest, strict typing fixtures and the [interpreter probes](COMPATIBILITY.md). |
| Ubuntu 26.04 under WSL, x64 | 11 Rust unit tests and one lifecycle test passed. Python 3.14.4 passed 16 cases with two Windows-only skips. Use the repository pytest configuration for asyncio auto mode. Cross-linked debug binaries and manually staged modules do **not** establish Linux package support. |
| Interoperability | Both systems exercised all 64 ordered example pairs, eight invalid endpoint cases, eight accept deadlines and the bidirectional Rust, Python and Node contract checks. |
| Automation | Local actionlint with ShellCheck and workflow policy tests passed. Cargo audits for three locks (RustSec database `013a20c60`), the locked uv audit and recursive Yarn audit reported no findings. This is not a hosted CI run. The [full benchmark](docs/MEASUREMENTS.md) used Windows named pipes. |

### Regression checks

- **Windows lifecycle:** an unread pipe previously delayed EOF on an unrelated connection. With the new wheel, independent EOF arrived before releasing the unread peer. After a partial 16 MiB send, cancellation, close and deadline expiration each left independent connections usable in both directions. The Rust suite also covered a rejected opening with a blocked drain. Two quota cycles each reached 64 live ends, returned `LIMIT`, then admitted a replacement after close. Close is not a delivery guarantee.
- **Python typing:** `taunicorn` and `_taunicorn` resolved from the installed distribution without extra search paths. Factory methods passed. Eight invalid constructor calls produced the intended argument diagnostics, not missing imports. To ship the discoverable native stub, only the `pyproject.toml` entry in the unpublished plan's output hashes changed. The previous plan was preserved separately as `pre-correction-plan-2.0.0.json` (SHA-256 `cd5c08b8198226c760642d10069281c236ffac57172ad8934a7931296ba9f6b8`).
- **Release preview:** the adapter now stages the build scripts before versioning. The workflow no longer copies an older test manifest over the prepared one. A disposable patch proposal produced all four test archives and passed revalidation. Source version and output hashes remained unchanged. Preview archives without a Git revision are not release evidence.
- **Runtime limits:** a missing Tokio context and a blocking call inside Tokio returned `RUNTIME` in an external consumer. An I/O-only Tokio runtime with timers disabled still panicked (isolated process exit 101). Enable both I/O and time, for example with `Builder::enable_all()`, and keep the runtime alive.
- **WSL startup:** one earlier `tests/contract.py` run timed out waiting ten seconds for the Node listener's `ready` line. Three consecutive runs passed on the corrected Linux snapshot with the deadline unchanged. The cause is unknown. If repeated, capture child exit status, stderr and startup, module-load and listen times separately.

The native-path scanner now distinguishes a drive-like sequence inside executable instructions from real Windows paths, including UTF-16LE names. The private npm guard still rejects the local distribution in strict mode. Neither an archive inventory nor a successful local test is permission to publish. There was no native macOS or FreeBSD run.

### Separate follow-up: UTF-16LE UNC paths

Branch `fix/utf16le-unc-scan` starts at the frozen handover `0afbb35bc52df03335a3999f8d1de6311d1d10f4`. The original inspector returned success for strict test archives containing Unicode share names. The [artifact check](docs/ARTIFACTS.md) now inspects UTF-16LE UNC roots before removing NUL bytes. This changes release tooling, not the IPC library, API, package versions or archived release plan.

Run `python -I -B tests/test_artifacts.py -v` to repeat the regression checks. On Windows x64, the two new cases passed on CPython 3.11.17, 3.14.7 and 3.15.3. Reinspection of both existing Windows builds from the frozen commit produced byte-identical inventories and CycloneDX reports relative to each build's own originals. Both strict checks still refused `private-npm`. These are rescans, not new builds or proof that the two builds were identical. The platform and distribution limits below still apply.

## Next decisions

- **P0:** obtain native runner results for every supported release target, verify distinct-account denials and review unsafe OS calls. Review any new evidence against [the acceptance criteria](REMEDIATION_PLAN.md).
- **P0:** resolve the private single-host npm layout, package ownership, redistribution rights, third-party notices, reproducibility and signed provenance. Do not bypass strict artifact checks or `.changes/blockers.json`. The `publish-*` workflow names are historical; their jobs stage test builds only.
- **P1:** profile sustained concurrent loads, allocator behavior, resource reclamation after cancellation and crash recovery. Track the test host and full toolchain with each measurement. The current benchmark uses one in-flight request per pair.

No remote update, public tag, registry upload or release authorization is part of this handover.
