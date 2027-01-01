// SPDX-License-Identifier: MIT OR Apache-2.0
use {
  napi::bindgen_prelude::*,
  napi_derive::napi,
  std::sync::Arc,
  taunicorn::bindings::{Connection, IpcError, Server},
};

// Bound native snapshots across all JS connections, including queued and tiny writes.
static SNAPSHOTS: tokio::sync::Semaphore = tokio::sync::Semaphore::const_new(64 * 1024 * 1024);

fn ipc_error(error: IpcError) -> Error {
  Error::from_reason(error.code)
}

#[napi(js_name = "Server")]
/// A private local listener. Closing it leaves accepted streams alive.
pub struct IpcServer {
  inner: Server,
}

#[napi]
impl IpcServer {
  #[napi(factory)]
  /// Bind a private listener at endpoint (1-64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn listen(endpoint: String, timeout_ms: u32) -> Result<Self> {
    let inner = Server::listen(&endpoint, timeout_ms).await.map_err(ipc_error)?;
    Ok(Self { inner })
  }

  #[napi(factory, js_name = "listen_sync")]
  /// Bind a private listener at endpoint (1-64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn listen_sync(endpoint: String, timeout_ms: u32) -> Result<Self> {
    let inner = Server::listen_sync(&endpoint, timeout_ms).map_err(ipc_error)?;
    Ok(Self { inner })
  }

  #[napi]
  /// Wait for an authenticated connection. Closing the listener interrupts pending accepts. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn accept(&self, timeout_ms: u32) -> Result<IpcConnection> {
    let inner = self.inner.accept(timeout_ms).await.map_err(ipc_error)?;
    Ok(IpcConnection { inner: Arc::new(inner) })
  }

  #[napi(js_name = "accept_sync")]
  /// Wait for an authenticated connection. Closing the listener interrupts pending accepts. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn accept_sync(&self, timeout_ms: u32) -> Result<IpcConnection> {
    let inner = self.inner.accept_sync(timeout_ms).map_err(ipc_error)?;
    Ok(IpcConnection { inner: Arc::new(inner) })
  }

  #[napi]
  /// Signal cancellation and release this handle. Safe to repeat; never waits for a drain.
  pub fn close(&self) {
    self.inner.close();
  }

  #[napi(js_name = "close_async")]
  /// Signal cancellation asynchronously. No delivery acknowledgement is implied.
  pub async fn close_async(&self) {
    self.inner.close_async().await;
  }
}

#[napi(js_name = "Connection")]
/// An ordered, full-duplex stream. Reads and writes may progress independently.
pub struct IpcConnection {
  inner: Arc<Connection>,
}

#[napi]
impl IpcConnection {
  #[napi(factory)]
  /// Open a stream to a same-account endpoint without retrying a failed connection. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn connect(endpoint: String, timeout_ms: u32) -> Result<Self> {
    let inner = Connection::connect(&endpoint, timeout_ms).await.map_err(ipc_error)?;
    Ok(Self { inner: Arc::new(inner) })
  }

  #[napi(factory, js_name = "connect_sync")]
  /// Open a stream to a same-account endpoint without retrying a failed connection. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn connect_sync(endpoint: String, timeout_ms: u32) -> Result<Self> {
    let inner = Connection::connect_sync(&endpoint, timeout_ms).map_err(ipc_error)?;
    Ok(Self { inner: Arc::new(inner) })
  }

  #[napi]
  /// Write all data (0-16 MiB) in order. A cancelled partial write closes the stream. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn send(&self, env: Env, data: BufferSlice, timeout_ms: u32) -> Result<AsyncBlock<()>> {
    if data.len() > 16 * 1024 * 1024 {
      return Err(Error::from_reason("INVALID_ARGUMENT"));
    }
    let reservation = SNAPSHOTS
      .try_acquire_many(data.len().max(65536) as u32)
      .map_err(|_| Error::from_reason("LIMIT"))?;
    // Copy on the JS thread; the caller can mutate or detach its Buffer immediately.
    let data = data.to_vec();
    let inner = Arc::clone(&self.inner);
    AsyncBlockBuilder::new(async move {
      let _reservation = reservation;
      inner.send(&data, timeout_ms).await.map_err(ipc_error)
    })
    .build(&env)
  }

  #[napi(js_name = "send_sync")]
  /// Write all data (0-16 MiB) in order. A cancelled partial write closes the stream. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn send_sync(&self, data: BufferSlice, timeout_ms: u32) -> Result<()> {
    self.inner.send_sync(&data, timeout_ms).map_err(ipc_error)
  }

  #[napi]
  /// Read up to max_bytes (1-65536). Short reads are normal; an empty result means EOF. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  pub async fn receive(&self, max_bytes: u32, timeout_ms: u32) -> Result<Buffer> {
    self.inner.receive(max_bytes, timeout_ms).await.map(Buffer::from).map_err(ipc_error)
  }

  #[napi(js_name = "receive_sync")]
  /// Read up to max_bytes (1-65536). Short reads are normal; an empty result means EOF. Block up to timeout_ms milliseconds, including time in the I/O queue.
  pub fn receive_sync(&self, max_bytes: u32, timeout_ms: u32) -> Result<Buffer> {
    self.inner.receive_sync(max_bytes, timeout_ms).map(Buffer::from).map_err(ipc_error)
  }

  #[napi]
  /// Signal cancellation and release this handle. Safe to repeat; never waits for a drain.
  pub fn close(&self) {
    self.inner.close();
  }

  #[napi(js_name = "close_async")]
  /// Signal cancellation asynchronously. No delivery acknowledgement is implied.
  pub async fn close_async(&self) {
    self.inner.close_async().await;
  }
}
