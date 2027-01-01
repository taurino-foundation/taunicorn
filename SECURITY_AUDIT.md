# Security review scope — 2.0.0

The review covers the Rust admission boundary, stream lifetime, error conversion, Python and JavaScript buffer ownership, archive validation and read-only workflow policy. It is not a penetration test, independent certification or an approval to distribute binaries.

## Evidence and limits

The Windows run exercises the busy-pipe deadline, internal opening byte and normal token path. The Linux WSL run exercises directory rejection and same-user sockets. Tests do not establish isolation across different real user accounts, hostile filesystem implementations, high-integrity service configurations or containers. The macOS and FreeBSD branches still need native execution. See [tests](SECURITY_TESTS.md) and [open risks](VULNERABILITIES.md).

Re-run Cargo, uv and Yarn advisory checks on the final locks, compare artifact inventories to a new checkout and obtain independent review of all unsafe Windows token and Unix descriptor operations. No vulnerability scan establishes the absence of unknown defects.
