# Regression checks

Use [the development environment](DEVELOPMENT.md). Run from the repository root with a private Unix runtime directory where applicable.

| Command | Observable failure it detects |
| --- | --- |
| `cargo test --locked -p taunicorn` | Leaked admission permits, allocation before the read gate, blocked cancellation, invalid deadlines, partial-send replay or mixed-up clients. |
| `uv run --no-sync python -I -m pytest -q -ra` | Wrong identity prerequisites, opening-byte leakage, invalid data conversion, EOF or cancellation behavior. Platform-inapplicable cases are listed as skips. |
| `node .yarn/releases/yarn-4.18.1.cjs test` | Native override loading, coerced numbers, mutable send buffers, worker-thread failures or unbounded pending snapshots. |
| `python -I tests/test_artifacts.py` | Unexpected archives, bad metadata or inconsistent native payloads. |
| `python -I tests/test_wheel_paths.py` | Unrecognized local identifiers or damaged wheel metadata during path remapping. |

The [audit record](SECURITY_AUDIT.md) distinguishes exercised controls from untested deployment assumptions. Do not infer cross-account isolation from a same-account round trip.
