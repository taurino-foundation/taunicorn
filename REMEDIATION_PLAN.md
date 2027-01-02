# Release acceptance criteria

1. **P0, platform maintainers:** revalidate the [native checks](COMPATIBILITY.md) against the release bytes, investigate [binary path flags](SECURITY_AUDIT.md) and verify cross-account denials on each target. Attach run IDs, host details and failure logs. A cross-compile does not satisfy this gate.
2. **P0, release maintainers:** verify ownership and private reporting, resolve third-party rights, review signed inventories and ensure two independent builds contain no local paths. Reject inconsistent package metadata or mutable release inputs.
3. **P0, packaging maintainers:** require one unscoped `taunicorn` tarball containing the full native set declared in `package.json`. Individual host test tarballs cannot all occupy the same registry version. Require all six runners to install and test the same reviewed archive hash. Never bypass the private-package guard.

The [optional measurement work](docs/release/NON_BLOCKING_IMPROVEMENTS.md) is not a release prerequisite.

Keep [the blocker list](.changes/blockers.json) until reviewers have accepted the evidence. Closing these items does not grant publishing permission.
