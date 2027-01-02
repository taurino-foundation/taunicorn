# Installation from the source candidate

Run in the Git root, using Bash. Install native compilation tools first; see [compatibility](../COMPATIBILITY.md). Use a new checkout for distribution verification, before any development build writes an add-on. No public registry installation is assumed.

## Rust

```sh
cargo build --locked -p taunicorn
cargo build --locked --manifest-path examples/rust/Cargo.toml --target-dir target/examples-rust
```

For a sibling Cargo application whose directory sits next to this checkout, add the following dependency. The explicit constraint guards against a checkout at another version. An async application also needs a Tokio runtime with I/O and time enabled.

```toml
[dependencies]
taunicorn = { path = "../taunicorn/crates/rust", version = "=2.0.0" }
```

Use `use taunicorn::bindings::{Connection, Server};`. The [example manifest](../examples/rust/Cargo.toml) and the [standalone peer](../examples/rust/peer.rs) show complete consumer builds. A blocking call does not require the application to own a runtime.

## Python

```sh
uv sync --locked --no-install-project
uv run --no-sync maturin build --locked --release --out target/dev-wheels
uv pip install --no-deps --reinstall target/dev-wheels/*.whl
uv run --no-sync python -I tests/abi_smoke.py
```

Use a clean output folder and install exactly one compatible wheel. Import `Server` and `Connection` from `taunicorn`, not the private `_taunicorn` module. Use `await` within asyncio. The wheel contains the public stubs, private module type re-exports and an empty `py.typed` marker.

## Node.js and TypeScript

```sh
python -I scripts/release.py verify-yarn
node .yarn/releases/yarn-4.18.1.cjs install --immutable --mode=skip-build
node .yarn/releases/yarn-4.18.1.cjs build
node .yarn/releases/yarn-4.18.1.cjs tsc -p examples/typescript
```

ES modules use `import { Connection, Server } from 'taunicorn'`. CommonJS uses `const { Connection, Server } = require('taunicorn')`. Do not copy the `.node` file alone. Keep the export map, loader and matching native binary together. The [packaging guide](ARTIFACTS.md) explains the host-specific test tarball.

## Before opening a connection

Unix peers must share a private directory under [trusted ancestors](SECURITY.md). When the home directory qualifies, run `umask 077`, then `export XDG_RUNTIME_DIR="$(mktemp -d "$HOME/.tu.XXXXXX")"`. Otherwise use a dedicated directory as described in [troubleshooting](../TROUBLESHOOTING.md). Copy the resulting absolute path, not the command, to the other shell and set its umask too. Windows needs no runtime directory. Follow the [two-terminal walkthrough](EXAMPLES.md).
