# Release acceptance criteria

1. **P0, platform maintainers:** run hosted native checks and cross-account denial tests on each target. Attach run IDs, host details and failure logs to the review. A cross-compile does not satisfy this gate.
2. **P0, release maintainers:** verify ownership and private reporting, resolve third-party rights, review signed inventories and ensure two independent builds contain no local paths. Reject inconsistent package metadata or mutable release inputs.
3. **P0, packaging maintainers:** choose a distributable npm layout. Local tarballs contain one host binary and cannot all occupy the same registry version. Never bypass the private-package guard.
4. **P1, runtime maintainers:** measure sustained multi-client pressure, allocation counts, cancellation during OS work and crash recovery. Extend [the measured baseline](docs/MEASUREMENTS.md) only with reproducible data.

Keep [the blocker list](.changes/blockers.json) until reviewers have accepted the evidence. Closing these items does not grant publishing permission.
