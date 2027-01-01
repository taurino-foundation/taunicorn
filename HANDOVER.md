# Developer handover · Taunicorn 2.0.0

**Status: local source candidate; distribution is blocked.** The migration branch `migration/taunicorn-2.0.0` is based on `c78ae3f651dc3fe736530cc261fcf05926c10e54`. Use `git log --oneline c78ae3f..HEAD` for the actual migration commits. The previous history remains available. The [generator and backup inventory](docs/GENERATORS.md) records the inputs. The funding file, three issue-template files, Dependabot configuration and logo are preserved unchanged from that base.

## Where to start

1. Check `git status --short --branch` and `git rev-parse HEAD`. Clone the supplied Git bundle for a source revision, not the working directory. Do not copy caches, `.venv`, `node_modules`, `target` or native extensions from another build.
2. Follow [development](DEVELOPMENT.md) in a clean checkout, then [install the test archives](docs/ARTIFACTS.md). Use [compatibility](COMPATIBILITY.md) for tool versions and [troubleshooting](TROUBLESHOOTING.md) for environment failures. Set `XDG_RUNTIME_DIR` and `umask 077` on Unix. An ordinary local build needs no tokens, publishing environment or private paths. `GITHUB_SHA` is optional measurement metadata. The FreeBSD job selects its interpreter with `PYO3_PYTHON`.
3. Review the [architecture](docs/ARCHITECTURE.md), [trust boundary](THREAT_MODEL.md), [API](docs/API.md) and [examples](docs/EXAMPLES.md). The common contract covers two types, fourteen operations and seven error codes. Keep all language projections synchronized. This is a byte stream, not a message protocol. No user-space encryption or shared-memory transport is provided.
4. Check `python -I scripts/release.py candidate`. The consumed notes and hashes are in `.changes/archive/2.0.0/`. Future releases must go through [the Covector adapter](RELEASING.md). The next patch preview is disposable, not the project version.

## Evidence and limits

The local verification on 2027-01-01 used separate checkouts. Build outputs are not source inputs. Run the commands in [DEVELOPMENT.md](DEVELOPMENT.md) and [the consumer guide](docs/ARTIFACTS.md) to reproduce them.

| Scope | Observed result |
| --- | --- |
| Windows x64 | Eight Rust unit tests, one lifecycle integration test and one doctest passed. The Python suite passed 14 cases with two Unix-only skips. Seven Node tests passed, including worker-thread IPC. The infrastructure suite passed 52 tests, including a real disposable Covector preview. |
| Consumer packages | A standalone Cargo consumer linked the extracted crate without renaming it. The installed npm archive passed ESM, CommonJS and TypeScript checks. The wheel built from the sdist passed stubtest, strict typing fixtures and the [interpreter probes](COMPATIBILITY.md). |
| Ubuntu 26.04 under WSL, x64 | Nine Rust unit tests and one lifecycle test passed. Python passed 14 cases with two Windows-only skips. The isolated test tree needed the repository's `pyproject.toml` for pytest asyncio auto mode. These cross-linked debug binaries and manually staged modules do **not** establish Linux package support. |
| Interoperability | Both systems exercised all 64 ordered example pairs, eight invalid endpoint cases, eight accept deadlines and the bidirectional Rust, Python and Node contract checks. |
| Automation | Local actionlint with ShellCheck and workflow policy tests passed. This is not a hosted CI run. The [full benchmark](docs/MEASUREMENTS.md) used Windows named pipes. |

The native-path scanner now distinguishes a drive-like sequence inside executable instructions from real Windows paths, including UTF-16LE names. The private npm guard still rejects the local distribution in strict mode. Neither an archive inventory nor a successful local test is permission to publish. There was no native macOS or FreeBSD run.

## Next decisions

- **P0:** obtain native runner results for every supported release target, verify distinct-account denials and review unsafe OS calls. Review any new evidence against [the acceptance criteria](REMEDIATION_PLAN.md).
- **P0:** resolve the private single-host npm layout, package ownership, redistribution rights, third-party notices, reproducibility and signed provenance. Do not bypass strict artifact checks or `.changes/blockers.json`. The `publish-*` workflow names are historical; their jobs stage test builds only.
- **P1:** profile sustained concurrent loads, allocator behavior, resource reclamation after cancellation and crash recovery. Track the test host and full toolchain with each measurement. The current benchmark uses one in-flight request per pair.

No remote update, public tag, registry upload or release authorization is part of this handover.
