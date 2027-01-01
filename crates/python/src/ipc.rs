// SPDX-License-Identifier: MIT OR Apache-2.0
use {
  pyo3::{
    exceptions::PyRuntimeError,
    prelude::*,
    pybacked::PyBackedBytes,
    types::{PyBytes, PyInt},
  },
  pyo3_async_runtimes::tokio::future_into_py,
  std::future::Future,
  taunicorn::bindings::{self, IpcError},
};

fn error(e: IpcError) -> PyErr {
  PyRuntimeError::new_err(e.code)
}

fn invalid() -> PyErr {
  PyRuntimeError::new_err("INVALID_ARGUMENT")
}

// Keep Python bool, __index__ coercions and extraction errors out of the wire contract.
fn integer(value: &Bound<'_, PyAny>) -> PyResult<u32> {
  if !value.is_exact_instance_of::<PyInt>() {
    return Err(invalid());
  }
  value.extract().map_err(|_| invalid())
}

fn timeout(value: &Bound<'_, PyAny>) -> PyResult<u32> {
  let ms = integer(value)?;
  if !(1..=i32::MAX as u32).contains(&ms) {
    return Err(invalid());
  }
  Ok(ms)
}

fn target(endpoint: &Bound<'_, PyAny>, timeout_ms: &Bound<'_, PyAny>) -> PyResult<(String, u32)> {
  Ok((endpoint.extract().map_err(|_| invalid())?, timeout(timeout_ms)?))
}

fn bytes(data: Bound<'_, PyAny>) -> PyResult<PyBackedBytes> {
  data.cast_into::<PyBytes>().map(PyBackedBytes::from).map_err(|_| invalid())
}

fn pending<T>(
  py: Python<'_>,
  op: impl Future<Output = Result<T, IpcError>> + Send + 'static,
) -> PyResult<Bound<'_, PyAny>>
where
  T: for<'py> IntoPyObject<'py> + Send + 'static,
{
  future_into_py(py, async move { op.await.map_err(error) })
    .map_err(|_| PyRuntimeError::new_err("RUNTIME"))
}

#[pyclass(module = "taunicorn", frozen)]
/// A private local listener. Closing it leaves accepted streams alive.
pub(super) struct Server(bindings::Server);

#[pymethods]
impl Server {
  #[staticmethod]
  /// Bind a private listener at endpoint (1-64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Block up to timeout_ms milliseconds, including time in the I/O queue.
  fn listen_sync(
    py: Python<'_>,
    endpoint: &Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Self> {
    let (name, ms) = target(endpoint, timeout_ms)?;
    py.detach(|| bindings::Server::listen_sync(&name, ms)).map(Self).map_err(error)
  }

  #[staticmethod]
  /// Bind a private listener at endpoint (1-64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Wait up to timeout_ms milliseconds, including time in the I/O queue.
  fn listen<'py>(
    py: Python<'py>,
    endpoint: &Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Bound<'py, PyAny>> {
    let (name, ms) = target(endpoint, timeout_ms)?;
    pending(py, async move { bindings::Server::listen(&name, ms).await.map(Self) })
  }

  /// Wait for an authenticated connection. Closing the listener interrupts pending accepts. Block up to timeout_ms milliseconds, including time in the I/O queue.
  fn accept_sync(&self, py: Python<'_>, timeout_ms: &Bound<'_, PyAny>) -> PyResult<Connection> {
    let ms = timeout(timeout_ms)?;
    py.detach(|| self.0.accept_sync(ms)).map(Connection).map_err(error)
  }

  /// Wait for an authenticated connection. Closing the listener interrupts pending accepts. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  fn accept<'py>(
    slf: Py<Self>,
    py: Python<'py>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Bound<'py, PyAny>> {
    let ms = timeout(timeout_ms)?;
    pending(py, async move { slf.get().0.accept(ms).await.map(Connection) })
  }

  /// Signal cancellation and release this handle. Safe to repeat; never waits for a drain.
  fn close(&self, py: Python<'_>) {
    py.detach(|| self.0.close());
  }

  /// Signal cancellation asynchronously. No delivery acknowledgement is implied.
  fn close_async(slf: Py<Self>, py: Python<'_>) -> PyResult<Bound<'_, PyAny>> {
    pending(py, async move {
      slf.get().0.close_async().await;
      Ok(None::<()>)
    })
  }
}

#[pyclass(module = "taunicorn", frozen)]
/// An ordered, full-duplex stream. Reads and writes may progress independently.
pub(super) struct Connection(bindings::Connection);

#[pymethods]
impl Connection {
  #[staticmethod]
  /// Open a stream to a same-account endpoint without retrying a failed connection. Block up to timeout_ms milliseconds, including time in the I/O queue.
  fn connect_sync(
    py: Python<'_>,
    endpoint: &Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Self> {
    let (name, ms) = target(endpoint, timeout_ms)?;
    py.detach(|| bindings::Connection::connect_sync(&name, ms)).map(Self).map_err(error)
  }

  #[staticmethod]
  /// Open a stream to a same-account endpoint without retrying a failed connection. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  fn connect<'py>(
    py: Python<'py>,
    endpoint: &Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Bound<'py, PyAny>> {
    let (name, ms) = target(endpoint, timeout_ms)?;
    pending(py, async move { bindings::Connection::connect(&name, ms).await.map(Self) })
  }

  /// Write all data (0-16 MiB) in order. A cancelled partial write closes the stream. Block up to timeout_ms milliseconds, including time in the I/O queue.
  fn send_sync(
    &self,
    py: Python<'_>,
    data: Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<()> {
    let ms = timeout(timeout_ms)?;
    let data = bytes(data)?;
    py.detach(|| self.0.send_sync(&data, ms)).map_err(error)
  }

  /// Write all data (0-16 MiB) in order. A cancelled partial write closes the stream. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  fn send<'py>(
    slf: Py<Self>,
    py: Python<'py>,
    data: Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Bound<'py, PyAny>> {
    let ms = timeout(timeout_ms)?;
    let data = bytes(data)?;
    pending(py, async move {
      slf.get().0.send(&data, ms).await?;
      Ok(None::<()>)
    })
  }

  /// Read up to max_bytes (1-65536). Short reads are normal; an empty result means EOF. Block up to timeout_ms milliseconds, including time in the I/O queue.
  fn receive_sync(
    &self,
    py: Python<'_>,
    max_bytes: &Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Vec<u8>> {
    let ms = timeout(timeout_ms)?;
    let n = integer(max_bytes)?;
    py.detach(|| self.0.receive_sync(n, ms)).map_err(error)
  }

  /// Read up to max_bytes (1-65536). Short reads are normal; an empty result means EOF. Wait up to timeout_ms milliseconds, including time in the I/O queue.
  fn receive<'py>(
    slf: Py<Self>,
    py: Python<'py>,
    max_bytes: &Bound<'_, PyAny>,
    timeout_ms: &Bound<'_, PyAny>,
  ) -> PyResult<Bound<'py, PyAny>> {
    let ms = timeout(timeout_ms)?;
    let n = integer(max_bytes)?;
    pending(py, async move { slf.get().0.receive(n, ms).await })
  }

  /// Signal cancellation and release this handle. Safe to repeat; never waits for a drain.
  fn close(&self, py: Python<'_>) {
    py.detach(|| self.0.close());
  }

  /// Signal cancellation asynchronously. No delivery acknowledgement is implied.
  fn close_async(slf: Py<Self>, py: Python<'_>) -> PyResult<Bound<'_, PyAny>> {
    pending(py, async move {
      slf.get().0.close_async().await;
      Ok(None::<()>)
    })
  }
}
