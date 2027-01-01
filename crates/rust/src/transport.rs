// SPDX-License-Identifier: MIT OR Apache-2.0
//! Transport ownership. The only constructors pass through account admission.
use crate::{
  compliance::{self, IpcCompliancePolicyEngine, Lease},
  RawListener, RawStream,
};
use anyhow::{anyhow, Result};
use interprocess::local_socket::traits::tokio::Listener as _;
use std::sync::{
  atomic::{AtomicBool, Ordering},
  Arc, Mutex as State,
};
use tokio::{
  io::{AsyncReadExt, AsyncWriteExt},
  sync::Mutex,
};
use tokio_util::sync::CancellationToken;

// A waiter never holds the state lock across an await. Close removes ownership
// immediately; outstanding I/O retains its own reference and its quota lease.
struct Handle<T> {
  value: State<Option<Arc<T>>>,
  stopped: CancellationToken,
}
impl<T> Handle<T> {
  fn new(value: T) -> Self {
    Self { value: State::new(Some(Arc::new(value))), stopped: CancellationToken::new() }
  }
  fn get(&self) -> Result<Arc<T>> {
    self.value.lock().unwrap_or_else(|e| e.into_inner()).clone().ok_or_else(|| anyhow!("closed"))
  }
  fn close(&self) {
    self.stopped.cancel();
    let released = self.value.lock().unwrap_or_else(|e| e.into_inner()).take();
    drop(released);
  }
  async fn until_closed<R>(
    &self,
    work: impl std::future::Future<Output = Result<R>>,
  ) -> Result<R> {
    tokio::select! {
      biased;
      _ = self.stopped.cancelled() => Err(anyhow!("closed")),
      result = work => result,
    }
  }
}

pub(super) struct Server(Handle<RawListener>);
impl Server {
  pub(super) async fn listen_private(name: &str) -> Result<Self> {
    compliance::validate(name)?;
    Ok(Self(Handle::new(compliance::listen(name).await?)))
  }
  pub(super) async fn accept(&self) -> Result<Connection> {
    self
      .0
      .until_closed(async {
        let raw = self.0.get()?.accept().await?;
        let lease = compliance::accept(&raw, &IpcCompliancePolicyEngine::default()).await?;
        Ok(Connection::new(raw, lease))
      })
      .await
  }
  pub(super) fn close(&self) {
    self.0.close();
  }
  pub(super) fn is_stopped(&self) -> bool {
    self.0.stopped.is_cancelled()
  }
}

struct Stream {
  raw: RawStream,
  _lease: Lease,
}

#[cfg(windows)]
impl Drop for Stream {
  fn drop(&mut self) {
    use std::os::windows::io::{AsHandle, AsRawHandle};
    use windows_sys::Win32::System::IO::CancelIoEx;

    let RawStream::NamedPipe(pipe) = &self.raw;
    // Skip interprocess's background drain. Mio also retains pending writes on drop.
    pipe.inner().assume_flushed();
    // SAFETY: the last Stream owner still holds the live handle. No pending I/O is normal.
    unsafe { CancelIoEx(pipe.as_handle().as_raw_handle(), std::ptr::null()) };
  }
}

pub(super) struct Connection {
  stream: Handle<Stream>,
  reader: Mutex<()>,
  writer: Mutex<()>,
  eof: AtomicBool,
}

// Drop runs before releasing the writer mutex, even when a timeout or caller
// drops the future. A subsequent sender must never append to an abandoned prefix.
struct PartialSend<'a> {
  stream: &'a Handle<Stream>,
  partial: bool,
}
impl Drop for PartialSend<'_> {
  fn drop(&mut self) {
    if self.partial {
      self.stream.close();
    }
  }
}
impl Connection {
  fn new(raw: RawStream, lease: Lease) -> Self {
    Self {
      stream: Handle::new(Stream { raw, _lease: lease }),
      reader: Mutex::new(()),
      writer: Mutex::new(()),
      eof: AtomicBool::new(false),
    }
  }
  pub(super) async fn connect_private(name: &str) -> Result<Self> {
    let (raw, lease) = compliance::connect(name, &IpcCompliancePolicyEngine::default()).await?;
    Ok(Self::new(raw, lease))
  }
  pub(super) fn close(&self) {
    self.stream.close();
  }
  pub(super) fn is_closed(&self) -> bool {
    self.stream.stopped.is_cancelled()
  }
  pub(super) async fn read_bytes(&self, size: usize) -> Result<Vec<u8>> {
    self
      .stream
      .until_closed(async {
        let _reader = self.reader.lock().await;
        let stream = self.stream.get()?;
        if self.eof.load(Ordering::Acquire) {
          return Ok(Vec::new());
        }
        // Allocate only for the active reader, never for queued futures.
        let mut bytes = vec![0; size];
        let n = (&stream.raw).read(&mut bytes).await.inspect_err(|_| self.close())?;
        if n == 0 {
          self.eof.store(true, Ordering::Release);
        }
        bytes.truncate(n);
        Ok(bytes)
      })
      .await
  }
  pub(super) async fn send(&self, mut data: &[u8]) -> Result<()> {
    self
      .stream
      .until_closed(async {
        let _writer = self.writer.lock().await;
        let stream = self.stream.get()?;
        let mut guard = PartialSend { stream: &self.stream, partial: false };
        while !data.is_empty() {
          let chunk = &data[..data.len().min(65536)];
          let n = (&stream.raw).write(chunk).await.inspect_err(|_| self.close())?;
          if n == 0 {
            self.close();
            return Err(anyhow!("no progress on stream"));
          }
          data = &data[n..];
          guard.partial = !data.is_empty();
        }
        Ok(())
      })
      .await
  }
}
