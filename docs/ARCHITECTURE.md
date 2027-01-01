# Architecture: one admitted byte stream

```text
Rust consumer       Python / asyncio        Node / JS or TS
      |                 | PyO3                 | Node-API
      +-----------------+----------------------+
                        v
           bindings: validation, deadlines, errors
                        |
           transport: listener, stream, cancellation
                        |
           admission: same account, leases, budgets
                   /               \
          named pipes           Unix sockets
```

[Public operations](API.md) live in `crates/rust/src/bindings.rs`. The Python and JavaScript `cdylib` crates depend on the core, not each other. The Rust crate has no interpreter dependency. The Python facade re-exports native types. TypeScript describes the Node loader rather than implementing a second transport.

## Lifetime and scheduling

The async caller supplies Tokio, directly or through its binding. Blocking Rust calls use a lazily created process-local two-worker runtime, never a nested `block_on`. They reject entry from Tokio. The runtime persists for the process lifetime; do not fork a live runtime. PyO3 detaches during blocking work and keeps immutable Python data alive. Async Node writes reserve capacity before copying into Rust, since a JS buffer can change while an operation is pending. A shared buffer is first copied on the JS side; concurrent mutation is not a coherent snapshot. Normal async snapshots share a 64 MiB reservation budget, charging at least 64 KiB per call.

The handle stores an optional reference-counted resource behind a short synchronous lock. No await holds that lock. An operation takes its own reference. Closing signals cancellation and drops the owner's reference. In-flight futures or blocking admission work may outlive that signal. A stream lease is released on final drop, not on request to close. The read and write gates are separate. A waiting reader reserves its result buffer only after entering the gate and checking EOF. A partially completed send has a drop guard: if interrupted after progress, it invalidates the stream rather than silently continuing a truncated record.

```text
Listener: bind -> listening -> accepting -> listening -> close
                               | admitted
                               v
Stream:                       open -> read EOF -> close
                               +--> interrupted partial write -> closed
```

## Data model

The transport is binary and unframed. A `send` can be split across reads or coalesced with later writes. An application can prefix a bounded payload with a length, reject invalid sizes before allocating and cap the total assembly deadline. There is no automatic negotiation or replay. The duplex demonstration uses fixed local tokens; the performance suite uses a sequence number and a known size. Neither protocol changes the public stream. A shared-memory data plane, message broker and remote network transport are not part of this candidate.

See [admission details](SECURITY.md), [binding decision](ADR-bindings.pdf), [release decision](ADR-release.pdf) and [implementation map](IMPLEMENTATION_PLAN.md).
