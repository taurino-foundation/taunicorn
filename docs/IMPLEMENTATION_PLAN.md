# Implementation map

| Responsibility | Source | Acceptance check |
| --- | --- | --- |
| Public contract | `crates/rust/src/bindings.rs` and `tests/contract.json` | Rust consumer, Python inspection and Node runtime checks |
| Admission | `crates/rust/src/compliance/` | Native peer tests and platform-specific permission checks |
| Full-duplex state | `crates/rust/src/transport.rs` | Concurrency, short reads, interruption and EOF |
| Python adapter | `crates/python/` and `bindings/python/` | Installed wheel, stubtest, mypy and pytest |
| Node adapter | `crates/javascript/` and `bindings/javascript/` | ESM, CommonJS, TypeScript, workers and AVA |
| Interoperability | `examples/` | All ordered process pairs in both modes |
| Distribution | `scripts/` and `.changes/` | Candidate, lock, archive and consumer checks |

See [remaining release work](../REMEDIATION_PLAN.md). No compatibility aliases, remote transports or hidden message codecs are exposed by this API.
