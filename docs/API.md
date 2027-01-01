# Public byte-stream API

Rust: `taunicorn::bindings::{Server, Connection}`. Python: `from taunicorn import Server, Connection`. JavaScript and TypeScript: `import { Server, Connection } from 'taunicorn'`. CommonJS exports the same object as the ESM default. Rust uses `::` for factories. Create handles through factories, never by calling constructors.

No optional arguments or defaults. Read each row left to right as equivalent operations. Methods return the indicated value directly or through a Rust future, Python awaitable or JavaScript promise. Rust wraps fallible values in `Result<T, IpcError>`. Unit means `()`, `None` or `undefined`.

| Blocking call | Asynchronous call | Success and side effects |
| --- | --- | --- |
| `Server.listen_sync(endpoint, timeout_ms)` | `Server.listen(endpoint, timeout_ms)` | Bind a new local endpoint; return `Server`. Does not overwrite stale paths. |
| `server.accept_sync(timeout_ms)` | `server.accept(timeout_ms)` | Admit a peer and return a new `Connection`. A listener can accept again. |
| `Connection.connect_sync(endpoint, timeout_ms)` | `Connection.connect(endpoint, timeout_ms)` | Return a `Connection` to an existing listener. No automatic reconnect. On Windows only, a busy pipe may be retried before a handle is obtained. |
| `connection.send_sync(data, timeout_ms)` | `connection.send(data, timeout_ms)` | Write all bytes in order, then return unit. Success does not imply the peer read or processed them. |
| `connection.receive_sync(max_bytes, timeout_ms)` | `connection.receive(max_bytes, timeout_ms)` | Return one chunk up to the limit. Empty means EOF, including repeated reads after EOF. |
| `server.close()` | `server.close_async()` | Signal pending accepts and release the listener. Existing streams stay independent. Return unit. |
| `connection.close()` | `connection.close_async()` | Cancel both directions without waiting for the peer to drain. Idempotent. Return unit. |

## Inputs and ownership

- `endpoint`: Rust `&str`, Python `str`, JS `string`; 1–64 ASCII letters, digits, hyphens, underscores or periods, no leading period. Use a fresh name. Do not depend on case distinctions or treat a name as a path or a secret. OS path limits still apply.
- `timeout_ms`: integer 1–2147483647. `max_bytes`: integer 1–65536. Rust uses `u32`, Python requires a plain `int` (not `bool`), Node requires a finite integer `number`. Do not pass coercible objects. A deadline includes waiting for the I/O gate after the native operation starts. Scheduling, argument conversion and non-yielding work are not bounded wall-clock time. Identity checks and connection admission also have a five-second ceiling.
- `data`: 0 through 16 MiB inclusive, Rust `&[u8]`, Python `bytes`, Node `Buffer`. An empty write does not signal EOF. Use immutable data for the duration of a call. Node snapshots async writes before returning; do not modify shared memory concurrently. Read results are owned `Vec<u8>`, `bytes` or `Buffer`.
- One reader and one writer can progress concurrently. Calls in one direction serialize; concurrent producers should coordinate if submission order matters. Close does not wait for outstanding references. Await or join tasks before assuming OS resources have been reclaimed.

## Failure handling

Rust exposes the error code as `IpcError.code` and its display text. Python reports `RuntimeError` with that text; Node throws or rejects with `Error.message`. Host-language call errors such as a missing required Python argument can occur before native validation. Handle errors around the call **and** the await. Cancellation by a host task can also surface as its own cancellation exception.

| Code | When to expect it | Response |
| --- | --- | --- |
| `INVALID_ARGUMENT` | Invalid endpoint, deadline, read size or write buffer | Correct the argument; never retry unchanged input. |
| `ACCESS_DENIED` | Unsafe directory, permissions, ACL, peer identity or policy failure | Check the account and private runtime directory. Do not disable checks. |
| `TIMEOUT` | I/O or admission deadline expired | Check peer readiness. A timed-out accept can be attempted again. A partial write closes the stream. |
| `LIMIT` | Admission, stream or native snapshot budget exhausted | Bound concurrency, finish open operations and release handles. |
| `RUNTIME` | Missing Tokio context for a Rust async factory or I/O call, failure to start or enter an executor, or a blocking Rust factory or I/O call inside Tokio | Use the async operation on a configured runtime or a separate blocking thread. |
| `IO` | Other system failures, including missing or occupied endpoints | Inspect the local environment and listener lifecycle. |
| `CLOSED` | An operation loses ownership after closure, cancellation or terminal stream failure | Stop using this handle; use a new session if appropriate. |

Use Tokio with I/O and time enabled; keep the creating runtime alive. If a Tokio context exists but timers are disabled, setting a deadline can **panic** instead of returning `RUNTIME`. Python async methods require a running asyncio loop. Do not run blocking I/O on an event-loop thread.

A successful close is **not** a flush. Unacknowledged data may be lost. After interruption the remote outcome may be unknown. Use application acknowledgements and idempotent request IDs where retries matter. See [working examples](EXAMPLES.md) and the [contract](../tests/contract.json).
