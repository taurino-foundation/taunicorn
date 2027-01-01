# Version 2.0.0 migration

The replacement uses one core package and import, `taunicorn`, with private adapter crates `python` and `javascript`. All owned manifests, including the example, benchmark and test package, use 2.0.0. The Python distribution takes its version from `crates/python/Cargo.toml`. Exact internal Cargo pins reject accidental mixing. A workspace's own identifier in a package-manager lock is not necessarily a publishable version.

The initial heterogeneous inputs are recorded only as provenance in the [migration plan](../.changes/archive/2.0.0/plan.json). This exception is not accepted for future proposals. See the [release process](../RELEASING.md).

Use the [public API](API.md) directly. Rebuild all peers together. Replace raw transport handles with a `Server` or `Connection`, provide a deadline to every I/O call, and implement message boundaries, authorization and delivery acknowledgement in the application. There are no aliases for the removed interfaces.
