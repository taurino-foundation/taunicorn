// SPDX-License-Identifier: MIT OR Apache-2.0
//! CPython entry point. Async work uses the event loop selected at call time.
use pyo3::prelude::*;
mod ipc;

/// Native factories for local byte streams. Import the public `taunicorn` package.
#[pymodule]
fn _taunicorn(m: &Bound<'_, PyModule>) -> PyResult<()> {
  m.add_class::<ipc::Server>()?;
  m.add_class::<ipc::Connection>()?;
  Ok(())
}
