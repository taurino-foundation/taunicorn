// SPDX-License-Identifier: MIT OR Apache-2.0
//! Same-account, full-duplex local IPC. Start with [`bindings`].
//!
//! A connection is an ordered byte stream, not a record queue. Reads may be short.
//! Keep the creating Tokio runtime alive until all of its handles are closed.
//! For Unix, set a private `XDG_RUNTIME_DIR` and a restrictive umask before startup.
#![deny(missing_docs)]

pub mod bindings;
mod compliance;
mod transport;
#[cfg(test)]
mod bindings_tests;

use compliance::AdmissionError;
use transport::{Connection, Server};

type RawListener = interprocess::local_socket::tokio::Listener;
type RawStream = interprocess::local_socket::tokio::Stream;

#[cfg(windows)]
fn get_async_socket_name(
  name: &str,
) -> anyhow::Result<interprocess::local_socket::Name<'static>> {
  use interprocess::local_socket::{GenericNamespaced, ToNsName};
  Ok(name.to_owned().to_ns_name::<GenericNamespaced>()?)
}
