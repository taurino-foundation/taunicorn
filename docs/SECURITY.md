# Native admission controls

## Unix

Choose a short, absolute, pre-existing `XDG_RUNTIME_DIR`. The final directory must belong to the effective user with mode `0700`. Ancestors must belong to that user or root and may not be writable by group or others. The directory walk uses file descriptors and refuses symbolic links. `/tmp` is not a suitable ancestor even with the sticky bit. Use a restrictive umask before starting threads. The library never changes the process-wide umask.

Linux pins the directory through `/proc/self/fd`, requests socket mode `0600` and uses mode checks. macOS rejects extended directory ACLs. FreeBSD refuses filesystems advertising NFSv4 ACLs and unsupported ACL checks. Neither target inherits a Linux guarantee. The socket must be owned by the account, writable by the owner and inaccessible to group and others. The connected peer's effective user ID is checked, not inferred from a pathname.

The filename is `taunicorn.<endpoint>.sock`. Stale names are not overwritten or automatically unlinked. After **both** processes exit, inspect the owner, type and location before retiring the private directory. Never delete an arbitrary path supplied by another process.

## Windows

The listener uses `taunicorn.private.<endpoint>` in the local named-pipe namespace. The client checks the owner and DACL on the opened object. A busy instance triggers bounded backoff before any user bytes are sent. The client sends an internal opening byte `0x01`; the server consumes it, queries the client token under impersonation and reverts before continuing. Failure to revert terminates the process rather than running subsequent work with another identity. An already impersonating accept thread is unsupported. An account SID, not a recycled PID, is the admission boundary.

## Limits and failure semantics

The default policy limits concurrent admission work to 64 slots, and live stream ends to 256 total and 64 per user per loaded core. These are not machine-wide quotas. Admission can time out independently of caller deadlines. Abandoned blocking work retains its slot until it exits. Use connection limits, request-rate controls and total deadlines at the application layer too. See [threats](../THREAT_MODEL.md), [tests](../SECURITY_TESTS.md) and [reporting](../SECURITY.md).
