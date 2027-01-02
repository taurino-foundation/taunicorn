# Developer handover · Taunicorn 2.0.0

**Status: 2.0.0 source candidate, not approved for distribution.** Use `release/taunicorn-2.0.0-acceptance` in `taurino-foundation/taunicorn`. The historical migration branch was `migration/taunicorn-2.0.0`, based on `c78ae3f651dc3fe736530cc261fcf05926c10e54`. Inspect `git log --oneline c78ae3f..HEAD`. The funding file, three issue-template files, Dependabot configuration and logo are unchanged from that base. The [backup inventory](docs/GENERATORS.md) records original inputs. See [current status](PROJECT_STATUS.md), [hosted checks](COMPATIBILITY.md) and [audit evidence](SECURITY_AUDIT.md) before relying on the historical results below.

```sh
git clone --branch release/taunicorn-2.0.0-acceptance https://github.com/taurino-foundation/taunicorn.git taunicorn-review
cd taunicorn-review
git status --short --branch
git rev-parse HEAD
git diff --exit-code c78ae3f -- .github/FUNDING.yml .github/ISSUE_TEMPLATE .github/dependabot.yml docs/images/logo.png
python -I scripts/release.py candidate
```

The npm name and both import forms use `taunicorn` only. The GitHub owner is not a package scope. The consumer must resolve the installed tarball, not a local self-import. Do not treat `npm whoami` as package authority or an anonymous 404 as a reservation.

## Where to start

1. Check `git status --short --branch` and `git rev-parse HEAD`. Use a fresh clone of the exact revision or the corresponding verified Git bundle. Do not copy caches, `.venv`, `node_modules`, `target` or native extensions from another build.
2. Follow [development](DEVELOPMENT.md) in a clean checkout, then [install the test archives](docs/ARTIFACTS.md). Use [compatibility](COMPATIBILITY.md) for tool versions and [troubleshooting](TROUBLESHOOTING.md) for environment failures. Set `XDG_RUNTIME_DIR` and `umask 077` on Unix. An ordinary local build needs no tokens, publishing environment or private paths. `GITHUB_SHA` is optional for measurements but mandatory for strict verification with `--verify-inventory`. For a local staging check, use the SHA of the clean producing checkout. The FreeBSD job selects its interpreter with `PYO3_PYTHON`.
3. Review the [architecture](docs/ARCHITECTURE.md), [trust boundary](THREAT_MODEL.md), [API](docs/API.md) and [examples](docs/EXAMPLES.md). The common contract covers two types, fourteen operations and seven error codes. Keep all language projections synchronized. This is a byte stream, not a message protocol. No user-space encryption or shared-memory transport is provided.
4. Check `python -I scripts/release.py candidate`. The consumed notes and hashes are in `.changes/archive/2.0.0/`. Future releases must go through [the Covector adapter](RELEASING.md). The next patch preview is disposable, not the project version.

## Acceptance evidence · 2027-01-02

Use the [acceptance report](audit/reports/FINAL_PROJECT_ACCEPTANCE.md) to match each result to a revision, runner and archive. The installed Windows consumer test used a new CPython 3.14.9 environment, a new Node consumer with an empty cache and a release-mode Rust peer built against the unpacked crate, not the workspace.

Run `gh run view 53271283689 --json headSha,conclusion,jobs` to verify all seven jobs at `056113d9ccbc3091a56a4b1fb4df8033628d60ea`. Inspect `gh run view 53271283689 --job 164972271521 --log` for the FreeBSD guest's four archive checks, installed CPython 3.12 wheel and IPC results. See [the post-review results](audit/reports/FINAL_PROJECT_ACCEPTANCE.md#post-review-hosted-results) for unresolved macOS and FreeBSD path flags. Run `53260547256` at `28d567a` established installation on FreeBSD but did not run its general archive checks. The first six-target pass, `53237887443`, covered staged extensions only on FreeBSD. For each later commit, use `gh run list --commit "$(git rev-parse HEAD)"` and inspect actual steps. Native CI success is not a strict release check. The [Windows inventory](audit/evidence/windows-1774537.json) and [SBOM](audit/evidence/windows-1774537.cdx.json) are earlier, unsigned snapshots, not hashes for later checkouts.

The earlier WSL timeout was in the ten-second wait for a Node listener, before the client exchange. Repeats with an absolute isolated interpreter, `-I -W error`, the same deadline and a private runtime directory passed three contract runs plus the 64 example pairs, eight invalid endpoints and eight idle deadlines. The [startup samples](audit/evidence/wsl-ready-ms.json) measure monotonic time from spawning `node tests/peer.mjs ENDPOINT` to its first `ready` line. Each launch used a fresh name and a Rust client. Twenty serial starts ranged from 520.229 to 2050.519 ms; twenty in groups of four ranged from 611.573 to 696.786 ms. These are startup times, not IPC latency. The original stall did not recur; its root cause is not established. WSL used Windows-cross-linked binaries, not the hosted Linux packages.

The [independent review and clean checkout](audit/reports/FINAL_PROJECT_ACCEPTANCE.md#independent-review-and-clean-checkout--2027-01-02) cover the branch through `4301e9b`. An independent review of the `056113d` diff confirmed both fixes: mandatory strict checks before manual uploads and acceptance of the actual FreeBSD wheel. The [fresh Windows build at `056113d`](audit/reports/FINAL_PROJECT_ACCEPTANCE.md#independent-follow-up-and-fresh-build-at-056113d) used a new external CPython 3.14.7 consumer and a separate CPython 3.15.3 test environment. Keep the digests for `1774537`, `4301e9b` and `056113d` separate. None authorizes release.

## Historical migration checks · 2027-01-01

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

The native-path scanner distinguishes a drive-like sequence inside executable instructions from real Windows paths, including UTF-16LE names. The private npm guard rejects the local distribution in strict mode. Neither an archive inventory nor a successful local test is permission to publish. This historical phase did not include a native macOS or FreeBSD run.

### Separate follow-up: UTF-16LE UNC paths

Branch `fix/utf16le-unc-scan` starts at the frozen handover `0afbb35bc52df03335a3999f8d1de6311d1d10f4`. The original inspector returned success for strict test archives containing Unicode share names. The [artifact check](docs/ARTIFACTS.md) now inspects UTF-16LE UNC roots before removing NUL bytes. This changes release tooling, not the IPC library, API, package versions or archived release plan.

Run `python -I -B tests/test_artifacts.py -v` to repeat the regression checks. On Windows x64, the two new cases passed on CPython 3.11.17, 3.14.7 and 3.15.3. Reinspection of both existing Windows builds from the frozen commit produced byte-identical inventories and CycloneDX reports relative to each build's own originals. Both strict checks still refused `private-npm`. These are rescans, not new builds or proof that the two builds were identical. The platform and distribution limits below still apply.

## Next decisions

- **P0:** bind native test results to the exact release revision and distributable bytes, verify distinct-account denials and review unsafe OS calls. Review any new evidence against [the acceptance criteria](REMEDIATION_PLAN.md).
- **P0:** resolve the private single-host npm layout, package ownership, redistribution rights, third-party notices, reproducibility and signed provenance. Do not bypass strict artifact checks or `.changes/blockers.json`. The `publish-*` workflow names are historical. The private candidate cannot pass the [staging check](docs/ARTIFACTS.md#reproduce-the-staging-check-without-uploading), even for a Python or Rust bundle. Do not run a manual upload to diagnose a failed scan.
- **Limit:** the current benchmark uses one in-flight request per pair. See [non-blocking work](docs/release/NON_BLOCKING_IMPROVEMENTS.md).

The acceptance branch is separate from `main`. Neither a branch push nor a successful CI run is a merge, tag, registry upload or release authorization.
