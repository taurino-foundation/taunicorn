# Interoperable examples

Build the [selected language](USAGE.md) and start both programs under the same account. On Unix, first set `umask 077` and export the same private `XDG_RUNTIME_DIR` in both terminals. Start the server, wait for `ready`, then start the client within 30 seconds. Substitute a fresh endpoint for `orders-73` on each run. Each row demonstrates a pair; any server can be used with any client in the table.

| Implementation | Terminal A | Terminal B |
| --- | --- | --- |
| [Rust](../examples/rust/src/main.rs) | `target/examples-rust/debug/taunicorn-example sync server orders-73` | `target/examples-rust/debug/taunicorn-example async client orders-73` |
| [Python](../examples/python/duplex.py) | `uv run --no-sync python -I examples/python/duplex.py async server orders-73` | `uv run --no-sync python -I examples/python/duplex.py sync client orders-73` |
| [JavaScript](../examples/javascript/duplex.mjs) | `node examples/javascript/duplex.mjs sync server orders-73` | `node examples/javascript/duplex.mjs async client orders-73` |
| [TypeScript](../examples/typescript/async.mts) | `node examples/typescript/dist/async.mjs server orders-73` | `node examples/typescript/dist/sync.cjs client orders-73` |

**Basic:** start with the Rust server and the Python client. `listen_sync` creates the listener, `accept_sync` yields the peer and closing the listener leaves the accepted stream usable. The client uses `connect_sync`. Expect `received client` on the server and `received server` on the client.

**Intermediate:** switch both peers to async. In Rust, Python or JavaScript, replace `sync` with `async`. In TypeScript choose `dist/async.mjs` for async or `dist/sync.cjs` for [blocking calls](../examples/typescript/sync.cts). Writes and reads overlap. The examples deliberately read at most two bytes per call; they validate each prefix and fail on a premature EOF.

**Advanced:** pair the async TypeScript service with a blocking Rust client. The client sends `client`, validates `server`, sends the byte `!` and waits for EOF. The server waits for `client!` before closing. This final acknowledgement avoids relying on a close to flush data. Fixed expected lengths belong to this example, not to the library. For a variable-size exchange see the [benchmark workers](BENCHMARKS.md); for a binary probe see [the Rust peer](../examples/rust/peer.rs).

**Failure cases:** run a client with `../bad` as the endpoint to get `INVALID_ARGUMENT`, or start a server without a client to observe `TIMEOUT`. Individual data operations use five seconds. Never increase a timeout to mask a blocked event loop.

```sh
uv run --no-sync python -I tests/examples.py --timeouts
uv run --no-sync python -I tests/examples.py --only python javascript
```

The full runner compiles Rust and TypeScript, starts each ordered pair in separate processes, checks readiness, both outputs and exit codes, and bounds cleanup on failure. `--timeouts` also exercises an idle accept in every mode.
