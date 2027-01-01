# Two-process IPC benchmarks

`benchmark/run.py` runs a server and client of the **same language and mode** on one host. It uses only the [public API](../tests/contract.json). A Python controller starts and checks the workers; it does not relay payloads or time subprocesses. For mixed-language compatibility, use `tests/examples.py` instead. `yarn bench` still runs the separate one-byte, same-process preview for the README plotter.

See [measured results](MEASUREMENTS.md) for a complete Windows run and its limitations.

## Run from the repository root

Use the pinned Rust toolchain, Node 24, the local release add-on and a Python environment with the release wheel from the same revision. If those are already installed, skip the build. Otherwise, in a clean checkout (Bash):

```sh
python -I scripts/release.py verify-yarn
node .yarn/releases/yarn-4.18.1.cjs install --immutable --mode=skip-build
node .yarn/releases/yarn-4.18.1.cjs build
uv sync --locked --no-install-project
uv run --no-sync maturin build --locked --release --out target/bench-wheels
uv pip install --no-deps --reinstall target/bench-wheels/*.whl
```

Activate `.venv` or prefix the Python commands below with `uv run --no-sync`. Isolated Python (`-I`) ignores `PYTHONPATH` and user-site installations. The controller builds the isolated Rust binary with `cargo build --release --locked` and compiles the TypeScript operations with the repository's strict NodeNext compiler before starting any trials. `--only` restricts both preparation and execution.

On Windows the workers use a named pipe. On Unix use `umask 077` and a short, absolute, private `XDG_RUNTIME_DIR` as described in [the examples](EXAMPLES.md). If needed, use `export XDG_RUNTIME_DIR="$(mktemp -d "$HOME/.tu.XXXXXX")"` under a secure home directory. Do not use `/tmp`, relax permissions or follow symlinks. Remove the directory you created when finished.

```sh
python -I tests/test_benchmark.py
python -I benchmark/run.py --quick --out target/bench.json
python -I benchmark/run.py --out target/bench-full.json
python -I benchmark/run.py --only python rust --quick --out target/bench-subset.json
```

The tests include a real Python pair when the wheel is installed. For CI, run the tests and `--quick` after native builds and wheel installation, with the same private runtime directory. Save only the JSON from successful jobs, not binaries. Keep the existing preview step separate. Run the full suite on an idle host with fixed power settings; compare the same OS, architecture, toolchains, binding versions and build profiles. Do not treat smoke data or noisy shared runners as regression thresholds.

## Workload

| Profile   | Payload bytes → measured exchanges per trial                     | Fresh pairs per size and mode |
| --------- | ---------------------------------------------------------------- | ----------------------------: |
| `--quick` | 64 → 16, 131072 → 16                                             |                             2 |
| Default   | 64 → 2000, 4096 → 2000, 65536 → 512, 131072 → 256, 1048576 → 200 |                             5 |

Each trial uses a unique endpoint, a new process pair and one connection. Workers use Rust `Instant`, Python `perf_counter_ns` or Node `hrtime.bigint`. The TypeScript path executes compiled, typed calls to the same Node binding as JavaScript; they share a measurement loop, not two different transports. Rust sync runs outside Tokio; async uses a current-thread runtime. Python uses the installed PyO3 classes. Async timings include completion of the await, not just creation of the future or promise.

The server measures `listen`. After both workers signal readiness, the controller releases them to time `accept` and `connect`. These operations include peer scheduling and any lazy initialization inside the calls, not builds, module imports or process launch. Each trial warms up with `min(64, iterations // 4)` unreported echoes. Only one request is outstanding at a time.

Each frame starts with a little-endian 32-bit sequence number followed by the byte offset modulo 256. Both peers verify every byte, including warm-ups. A receive loops until the exact size has arrived, requesting at most 65536 bytes and never reading into another frame. The server echoes the validated frame. Both workers signal completion before either closes: successful send alone does not guarantee delivery. Every IPC call that accepts a timeout uses 5000 ms. A 60-second trial deadline also covers startup and close; stragglers are killed with a five-second cleanup budget per child. A mismatch, early EOF, timeout, invalid sample set or failed worker aborts the run. Only a complete report replaces `--out`; an older file may still exist after failure.

## Reading the JSON

`schema_version: 1` includes `started_utc`, `quick`, host/runtime metadata in `environment` and a `results` row for each language, mode and payload size. `revision` uses `GITHUB_SHA` when available. Record the local revision separately when comparing builds.

- `latency_ns` pools measured observations across trials: `count`, arithmetic `median` and nearest-rank `p95`, `p99`, `p99.9`. Startup and teardown calls have only one sample per trial. With few observations, tail values are often just the maximum. Nanosecond units are not a claim of nanosecond clock accuracy.
- `send` measures the client write; `receive` measures the remaining time until the complete echo has been assembled, including waiting for the server. `round_trip` spans both with the same timestamps. It excludes the client's final comparison but includes the server's validation. These are not one-way network latencies. `close_client`, `close_peer` and `close_server` time the client connection, accepted connection and listener separately, not OS reclamation.
- `payload_bytes_per_second` is aggregate echo goodput: twice the frame size times all measured exchanges divided by the sum of client batch durations in seconds. Each trial's `elapsed_ns` includes per-frame bookkeeping and verification but excludes warm-up, setup and shutdown. This is not a pipelined saturation test.
- `trials` records the execution PIDs reported at both barriers, not the PIDs of possible parent launchers. The controller rejects a PID change or decreasing CPU counter. `cpu_ns` is process user plus kernel time between the ready and exchange-complete barriers (including connect/accept and warm-up). Short trials can report zero at OS counter resolution. `peak_rss_bytes` is the process high-water mark through that second barrier, including runtime startup. The controller reads Linux `/proc` or Windows process counters; other systems report `null` for unavailable counters.