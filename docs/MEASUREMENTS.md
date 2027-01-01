# Windows named-pipe measurements · 2.0.0

Each full run below covers **198,720 validated round trips** in 40 configurations with 200 fresh process pairs. Both used Windows 11 build 26300, AMD64 family 23 model 96, eight logical CPUs, rustc 1.101.0, Node.js 24.22.3 and TypeScript 7.1.2. Neither run used signed distributions. The Python versions and code revisions differ; do not combine the two series or attribute changes to a single cause.

## Post-review run · 17:38:26 UTC

The [post-review data](measurements/windows-x64-ecab4d2.json) was collected on 2027-01-01 using CPython 3.15.3, the wheel built from the sdist and a rebuilt Node add-on. The controller recorded the local verification commit `1b5052cfae9b33b18212ec6d778cd7e42eeb821a` via `GITHUB_SHA` (source tree `ecab4d23936ca5770da0d6b905b199f25bf793ab`). This was not a hosted job. The brief smoke test is excluded.

| Client and server | Mode | Median (µs) | p95 (µs) | p99 (µs) | p99.9 (µs) | MiB/s at 1 MiB | CPU ms per pair | Peak MiB per process |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rust | sync | 53.80 | 93.30 | 114.30 | 177.10 | 653.42 | 1250.00 | 8.80 |
| rust | async | 33.40 | 53.40 | 76.40 | 135.40 | 620.36 | 1062.50 | 8.30 |
| python | sync | 99.00 | 130.20 | 180.40 | 648.90 | 492.25 | 1859.38 | 29.42 |
| python | async | 758.80 | 914.90 | 1048.10 | 1854.90 | 131.36 | 5312.50 | 29.91 |
| javascript | sync | 79.20 | 146.00 | 197.10 | 812.90 | 496.94 | 1765.62 | 316.66 |
| javascript | async | 250.05 | 371.90 | 817.80 | 2508.70 | 343.05 | 2375.00 | 113.36 |
| typescript | sync | 84.90 | 156.30 | 219.90 | 927.10 | 549.25 | 1609.38 | 317.75 |
| typescript | async | 256.60 | 363.90 | 666.60 | 1469.30 | 359.56 | 2390.62 | 113.41 |

Latency is for a 64-byte echo. Goodput, CPU and peak memory are for 1 MiB. The same-process Node preview was separate: 1,000 one-byte echoes, median 43.5 µs, p95 96.1 µs, p99 196.5 µs.

- Original Windows output SHA-256: `2777433ea6499fe0b677b9dfb092c5d321ea3b0e2a9bb2bddc810c09075be7cf`.
- Checked-in JSON SHA-256 after LF normalization only: `cda528736e11250609e070bc9f9ef8196ec51cf2f995bbf13eb0682be40d2168`.

## Earlier run · 14:36:56 UTC

These [earlier measurements](measurements/windows-x64.json) were taken on 2027-01-01 with CPython 3.14.7 before the final Windows lifecycle changes. The local working tree had no CI revision (`revision: null`). The engineering report describes this run.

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
