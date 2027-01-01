# Trust model

The intended peers run locally under one trusted account. Protect payloads, handle ownership and process availability across the account boundary. Trust the OS kernel, local account, loaded native code, package sources and deployment permissions. Neither the endpoint nor a PID identifies an authorized application.

| Threat | Control | Residual risk |
| --- | --- | --- |
| Different-account peer or substituted endpoint | Effective UID or SID checks, private directory or pipe DACL | A hostile process with the same account can impersonate a service. |
| Malformed data and resource exhaustion | Bounded chunks, send limits, deadlines, admission and copy budgets | A peer can stall, send excessive records or trigger application allocations. |
| Interrupted output | Serialized writes and closure after partial cancellation | A peer may have observed a prefix or the entire operation. |
| Stale paths and races | No automatic overwrite, restricted ancestors, descriptor checks | A crash can strand a name. Secure offline cleanup is the operator's responsibility. |
| Dependency or archive substitution | Lockfiles, pinned actions, metadata checks, independent installation | These checks are not signatures or provenance attestations. |

Do not cross a privilege boundary with a shared user identity. Isolate services under separate operating system policies if the same account cannot be trusted. There is no transport encryption, durable queue, replay protection, application authorization or exactly-once processing. Do not send secrets on the assumption that an endpoint name protects them.
