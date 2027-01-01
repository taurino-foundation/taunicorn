# Windows named-pipe measurements · 2.0.0

The [machine-readable results](measurements/windows-x64.json) cover **198,720 validated round trips** in 40 configurations, with 200 fresh process pairs. Started 2027-01-01 at 14:36:56 UTC on Windows 11 build 26300, AMD64 family 23 model 96, eight logical CPUs. Toolchain: rustc 1.101.0, CPython 3.14.7, Node.js 24.22.3 and TypeScript 7.1.2. The local working tree had no CI revision (`revision: null`). The release-mode build was measured before the handover commit. This is not a measurement of signed packages.

## Two different workloads

The four latency columns refer to **64-byte** payloads, with 10,000 observations in each row. The three right-hand columns refer to **1 MiB** payloads. Goodput counts both directions, not one-way bandwidth. CPU time is the median of the five per-trial sums for client and server, including warm-up. Peak resident memory is the maximum observed for any single worker in those trials, including startup; it is not the sum of simultaneous working sets.

| Client and server | Mode | Median (µs) | p95 (µs) | p99 (µs) | p99.9 (µs) | MiB/s at 1 MiB | CPU ms per pair | Peak MiB per process |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rust | sync | 61.10 | 98.00 | 130.90 | 646.20 | 634.34 | 1187.50 | 8.37 |
| rust | async | 31.50 | 45.20 | 71.50 | 109.30 | 733.11 | 906.25 | 8.29 |
| python | sync | 57.10 | 86.20 | 112.20 | 197.70 | 573.99 | 1453.12 | 29.00 |
| python | async | 649.20 | 840.30 | 970.20 | 2220.80 | 106.62 | 6500.00 | 29.53 |
| javascript | sync | 132.70 | 198.60 | 337.30 | 1195.90 | 485.63 | 1781.25 | 316.59 |
| javascript | async | 255.30 | 537.90 | 1409.40 | 3109.00 | 295.07 | 2859.38 | 113.26 |
| typescript | sync | 128.50 | 181.00 | 239.90 | 902.90 | 515.16 | 1718.75 | 316.61 |
| typescript | async | 208.20 | 346.70 | 575.70 | 1604.60 | 281.47 | 2562.50 | 113.35 |

The 1 MiB case requires multiple reads. The 64-byte case emphasizes dispatch and scheduling. Do not rank programming languages by these samples: JavaScript and compiled TypeScript call the same Node implementation at different times. The machine was not dedicated to benchmarking, power and affinity were not pinned and runtime allocation strategies differ. These figures are not a throughput ceiling, a regression threshold or a measure of per-call allocation. No allocator tracing, packet-loss or context-switch counter was collected.

## Reproduction and integrity

Follow the [benchmark guide](BENCHMARKS.md) and run `uv run --no-sync python -I benchmark/run.py --out target/full-pids.json`. Use a new output file. Compare the workload, tool versions, distributions and measurement windows before comparing numbers. The JSON includes all five payload sizes, per-operation percentiles and process counters. It does not contain every individual timestamp.

An earlier trial sampled the Windows virtual environment redirector instead of its Python child. That trial was discarded. All workers now report their own process IDs at both barriers. The regression test holds a live 32 MiB buffer and checks the interpreter identity and working set on supported counter platforms. The complete series above was rerun after the fix.

- Original Windows output SHA-256: `932b107be95e2c40b0adbc7700c1f1690f1f0f9b2fe1235168414ddb9d5055e8`.
- Checked-in JSON SHA-256 after LF normalization only: `1caa0277ea8aebdf380fb25010ed9de384b24b2fae63e04f89ddbe4ad2024ac1`.
- Separate `yarn bench` preview: 1,000 one-byte synchronous echoes in **one Node process**, median 45.0 µs, p95 108.7 µs, p99 173.7 µs. Do not mix this preview with the two-process results.
