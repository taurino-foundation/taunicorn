// SPDX-License-Identifier: MIT OR Apache-2.0
//! Common, same-account byte stream. All timeouts include queueing and are in milliseconds.
//! All fallible operations return [`IpcError`]. Supply a positive timeout no greater
//! than 2147483647 ms. Async factories and I/O require Tokio with I/O and time enabled.
//! With no current Tokio context they return `RUNTIME`. With a context but no timer,
//! setting a deadline can panic instead. Blocking factories and I/O inside Tokio return `RUNTIME`.
//!
//! ```
//! use taunicorn::bindings::Server;
//! let err = Server::listen_sync("bad/name", 100).err().unwrap();
//! assert_eq!(err.code, "INVALID_ARGUMENT");
//! ```
use crate::AdmissionError;
use std::{fmt, future::Future, sync::OnceLock, time::Duration};
use tokio::runtime::{Builder, Handle, Runtime};

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
/// Stable error used by all bindings. No OS paths are included.
pub struct IpcError {
  /// One of INVALID_ARGUMENT, ACCESS_DENIED, TIMEOUT, LIMIT, RUNTIME, IO or CLOSED.
  pub code: &'static str,
}
impl fmt::Display for IpcError {
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    f.write_str(self.code)
  }
}
impl std::error::Error for IpcError {}
type Result<T> = std::result::Result<T, IpcError>;
const INVALID: IpcError = IpcError { code: "INVALID_ARGUMENT" };
const CLOSED: IpcError = IpcError { code: "CLOSED" };
const RUNTIME: IpcError = IpcError { code: "RUNTIME" };
const TIMEOUT: IpcError = IpcError { code: "TIMEOUT" };

fn error(e: anyhow::Error) -> IpcError {
  let code = match e.downcast_ref::<AdmissionError>() {
    Some(AdmissionError::InvalidEndpoint) => return INVALID,
    Some(AdmissionError::AdmissionTimeout) => return TIMEOUT,
    Some(AdmissionError::StreamQuotaExceeded) => "LIMIT",
    Some(_) => "ACCESS_DENIED",
    None
      if e
        .downcast_ref::<std::io::Error>()
        .is_some_and(|e| e.kind() == std::io::ErrorKind::PermissionDenied) =>
    {
      "ACCESS_DENIED"
    }
    None => "IO",
  };
  IpcError { code }
}

fn sync<T>(op: impl Future<Output = Result<T>>) -> Result<T> {
  // Never block a Tokio executor or recursively enter block_on.
  if Handle::try_current().is_ok() {
    return Err(RUNTIME);
  }
  static RT: OnceLock<std::io::Result<Runtime>> = OnceLock::new();
  RT.get_or_init(|| Builder::new_multi_thread().worker_threads(2).enable_all().build())
    .as_ref()
    .map_err(|_| RUNTIME)?
    .block_on(op)
}

fn deadline(timeout_ms: u32) -> Result<Duration> {
  if timeout_ms == 0 || timeout_ms > i32::MAX as u32 {
    return Err(INVALID);
  }
  Ok(Duration::from_millis(timeout_ms.into()))
}

async fn timed<T>(timeout: Duration, op: impl Future<Output = anyhow::Result<T>>) -> Result<T> {
  Handle::try_current().map_err(|_| RUNTIME)?;
  tokio::time::timeout(timeout, op).await.map_err(|_| TIMEOUT)?.map_err(error)
}

/// A private local listener. Closing it leaves accepted streams alive.
pub struct Server(crate::Server);
/// An ordered, full-duplex stream. Reads and writes may progress independently.
pub struct Connection(crate::Connection);

impl Server {
  /// Bind a private listener at endpoint (1-64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn listen(endpoint: &str, timeout_ms: u32) -> Result<Self> {
    timed(deadline(timeout_ms)?, crate::Server::listen_private(endpoint)).await.map(Self)
  }
  /// Bind a private listener at endpoint (1-64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn listen_sync(endpoint: &str, timeout_ms: u32) -> Result<Self> {
    sync(Self::listen(endpoint, timeout_ms))
  }
  /// Wait for an authenticated connection. Closing the listener interrupts pending accepts. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn accept(&self, timeout_ms: u32) -> Result<Connection> {
    let result = timed(deadline(timeout_ms)?, self.0.accept()).await;
    if self.0.is_stopped() {
      return Err(CLOSED);
    }
    result.map(Connection)
  }
  /// Wait for an authenticated connection. Closing the listener interrupts pending accepts. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn accept_sync(&self, timeout_ms: u32) -> Result<Connection> {
    sync(self.accept(timeout_ms))
  }
  /// Signal cancellation and release this handle. Safe to repeat; never waits for a drain.
  pub fn close(&self) {
    self.0.close();
  }
  /// Signal cancellation asynchronously. No delivery acknowledgement is implied.
  pub async fn close_async(&self) {
    self.close();
  }
}

impl Connection {
  /// Open a stream to a same-account endpoint without retrying a failed connection. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn connect(endpoint: &str, timeout_ms: u32) -> Result<Self> {
    timed(deadline(timeout_ms)?, crate::Connection::connect_private(endpoint)).await.map(Self)
  }
  /// Open a stream to a same-account endpoint without retrying a failed connection. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn connect_sync(endpoint: &str, timeout_ms: u32) -> Result<Self> {
    sync(Self::connect(endpoint, timeout_ms))
  }
  /// Write all data (0-16 MiB) in order. A cancelled partial write closes the stream. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn send(&self, data: &[u8], timeout_ms: u32) -> Result<()> {
    let timeout = deadline(timeout_ms)?;
    if data.len() > 16 * 1024 * 1024 {
      return Err(INVALID);
    }
    if self.0.is_closed() {
      return Err(CLOSED);
    }
    let result = timed(timeout, self.0.send(data)).await;
    if result.is_err() && result != Err(TIMEOUT) && self.0.is_closed() {
      return Err(CLOSED);
    }
    result
  }
  /// Write all data (0-16 MiB) in order. A cancelled partial write closes the stream. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn send_sync(&self, data: &[u8], timeout_ms: u32) -> Result<()> {
    sync(self.send(data, timeout_ms))
  }
  /// One chunk, never a message boundary. Empty means EOF.
  /// Read up to max_bytes (1-65536). Short reads are normal; an empty result means EOF. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn receive(&self, max_bytes: u32, timeout_ms: u32) -> Result<Vec<u8>> {
    let timeout = deadline(timeout_ms)?;
    if !(1..=65536).contains(&max_bytes) {
      return Err(INVALID);
    }
    if self.0.is_closed() {
      return Err(CLOSED);
    }
    let result = timed(timeout, self.0.read_bytes(max_bytes as usize)).await;
    if result.is_err() && self.0.is_closed() {
      return Err(CLOSED);
    }
    result
  }
  /// Read up to max_bytes (1-65536). Short reads are normal; an empty result means EOF. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn receive_sync(&self, max_bytes: u32, timeout_ms: u32) -> Result<Vec<u8>> {
    sync(self.receive(max_bytes, timeout_ms))
  }
  /// Cancel both directions without waiting for a peer to drain the pipe.
  /// Signal cancellation and release this handle. Safe to repeat; never waits for a drain.
  pub fn close(&self) {
    self.0.close();
  }
  /// Signal cancellation. A suspended caller may hold either I/O gate indefinitely.
  /// Signal cancellation asynchronously. No delivery acknowledgement is implied.
  pub async fn close_async(&self) {
    self.close();
  }
}
