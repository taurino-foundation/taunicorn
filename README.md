# Taunicorn 2.0.0

![Taunicorn](docs/images/logo.png)

Taunicorn lets two processes on the same machine exchange binary data under the same operating system account. A Python service can talk to a Rust tool or a Node.js worker without opening a TCP port. Both peers can read and write at the same time.

**Status: 2.0.0 source candidate, not a public release.** See [acceptance evidence](PROJECT_STATUS.md). The npm package name is `taunicorn` (unscoped). Build from this checkout. Do not rely on a registry package with the same name. [Compatibility](COMPATIBILITY.md) separates tested environments from build targets. [Release gates](RELEASING.md) remain closed.

## What you get

- One Rust 2021 transport with Tokio, Windows named pipes and Unix domain sockets. Account checks are mandatory.
- Blocking and asynchronous APIs in Rust, Python (PyO3), JavaScript and TypeScript (Node-API). Names and argument order stay the same.
- Bounded reads, write limits, deadlines, cancellation and stable error codes. Both language packages ship type information.

This is an ordered **byte stream**. It does not preserve message boundaries, authenticate a particular executable, encrypt payloads or acknowledge processing. Use an application protocol to delimit records. Read the [trust model](THREAT_MODEL.md) before sending sensitive data.

## Quick start: run two processes

From the repository root, use Bash, a native compiler and linker, and rustup with the [pinned toolchain](rust-toolchain.toml). Use MSVC Build Tools and the Windows SDK on Windows. The Rust example needs no Python or Node installation.

```sh
cargo build --locked --manifest-path examples/rust/Cargo.toml --target-dir target/examples-rust
```

On Unix, use the following in the first shell only if your home and its ancestors meet the [directory requirements](docs/SECURITY.md). In particular, macOS may attach an extended ACL to the home directory. If so, use a short, private `0700` directory provided under a safe parent instead. In the second shell set `umask 077` and export the **same printed path** as `XDG_RUNTIME_DIR`. Skip this step on Windows.

```sh
umask 077
export XDG_RUNTIME_DIR="$(mktemp -d "$HOME/.tu.XXXXXX")"
printf '%s\n' "$XDG_RUNTIME_DIR"
```

Start a server. When it prints `ready`, start the client in a second shell within 30 seconds. Both shells must use the same local account and working directory.

```sh
# Terminal A
target/examples-rust/debug/taunicorn-example async server demo-42
```

```sh
# Terminal B
target/examples-rust/debug/taunicorn-example sync client demo-42
```

Expect `received client` and `received server`. Choose a fresh name for every run. Unix socket files remain in the private directory after close; clean up only your own directory after all users have exited. See [examples](docs/EXAMPLES.md) for all language pairs.

## Build and install the bindings

For development, use CPython 3.14, uv, Node.js 24 and the checked-in Yarn CLI. Build once from a clean Git checkout without an existing `.node` file, in addition to the compiler requirements above:

```sh
python -I scripts/build_dist.py --out target/check
uv sync --locked --no-install-project
uv pip install --no-deps target/check/dist/*.whl
mkdir target/consumer
printf '%s\n' '{"name":"taunicorn-consumer","private":true}' > target/consumer/package.json
npm install --prefix target/consumer --offline --ignore-scripts --no-audit --no-fund target/check/dist/*.tgz
cp tests/installed.mjs target/consumer/
node target/consumer/installed.mjs
```

This builds the Rust archive, source distribution, wheel from that source distribution and a **host-only** npm tarball. For Rust use a path dependency on `crates/rust`; for Python import `Server` and `Connection` from `taunicorn`; for Node use `import { Server, Connection } from 'taunicorn'` or `require('taunicorn')`. [Installation and usage](docs/USAGE.md) covers separate build paths and package boundaries.

## API at a glance

| Purpose | Blocking | Asynchronous |
| --- | --- | --- |
| Bind and accept | `Server.listen_sync`, `accept_sync` | `Server.listen`, `accept` |
| Dial | `Connection.connect_sync` | `Connection.connect` |
| Write and read | `send_sync`, `receive_sync` | `send`, `receive` |
| Cancel and close | `close` | `close_async` |

Use a positive timeout in milliseconds for every operation except close. A read may return fewer bytes than requested; an empty result means EOF. Never retry a timed-out write blindly. See [the complete API](docs/API.md) for parameter types, return values, cancellation and errors, and [architecture](docs/ARCHITECTURE.md) for the implementation.

## Verify and measure

After installation, run the following in the same environment. Keep the private Unix directory and restrictive umask for every process.

```sh
cargo test --locked --workspace
uv run --no-sync python -I -m pytest
node .yarn/releases/yarn-4.18.1.cjs test
uv run --no-sync python -I tests/examples.py --timeouts
uv run --no-sync python -I benchmark/run.py --quick --out target/quick.json
```

The [development guide](DEVELOPMENT.md) includes type checks, package tests and reference generation. The [benchmark guide](docs/BENCHMARKS.md) explains the workload and [local measurements](docs/MEASUREMENTS.md). Results describe a particular host, not a service-level guarantee.

## Project information

[Contributing](CONTRIBUTING.md) · [Conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Changes](CHANGELOG.md) · [Handover](HANDOVER.md)

For eligible project code, choose either the [MIT License](LICENSE/LICENSE-MIT) or [Apache License 2.0](LICENSE/LICENSE-APACHE) (`MIT OR Apache-2.0`). Third-party works retain their own terms. See [license status](LICENSE/LICENSE.status).
