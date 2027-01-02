# Non-blocking improvements

These items do not change the acceptance criteria for the 2.0.0 byte-stream API. The [release gates](../../REMEDIATION_PLAN.md) and [risk register](../../VULNERABILITIES.md) take precedence.

| Area | Improvement | How to evaluate it |
| --- | --- | --- |
| FreeBSD build tooling | Lock the isolated Maturin bootstrap dependencies as well as the source archive. The 1.17.3 source specifies minimum versions for `setuptools` and `setuptools-rust`. | Compare resolved build dependencies and outputs in two fresh guests. A pinned Maturin archive alone does not establish a reproducible build. |
| FreeBSD regression coverage | Check both `venv --without-pip` commands and the offline wheel installation into `target/env` explicitly in the [workflow policy test](../../tests/test_ci.py). | Verify that removing either environment or redirecting the installation to `target/tools` fails the test. Keep the installed ABI and IPC checks. |
| Installed npm probe | Have the standalone `tests/installed.mjs` probe compare the installed version with the candidate version, not just print it. Archive version checks remain mandatory. | Run it against a different version with the same package name and verify refusal. |
| Profiling | Attribute allocation counts, copies and context switches per payload size. | Record the profiler and overhead separately from [the two historical runs](../MEASUREMENTS.md). |
| Benchmark presentation | Plot the existing latency percentiles and goodput by process pair. | Keep the source revision, runtime and units visible. Do not combine data from different builds. |
| Diagnostics | Capture per-stage durations for listener startup, binding and the first exchange in the test harness. | Compare serial and concurrent startup without extending the deadline or logging endpoints and payloads. |
| Sustained load | Measure simultaneous clients, recovery after process crashes and resource reclamation after cancellation. | Record the host, toolchain, load duration and concurrency separately from the one-in-flight baseline. |
