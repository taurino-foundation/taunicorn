// SPDX-License-Identifier: MIT OR Apache-2.0
use crate::bindings::{Connection, Server};
use std::time::Duration;

fn endpoint() -> String {
  use std::sync::atomic::{AtomicU32, Ordering};
  static ID: AtomicU32 = AtomicU32::new(0);
  format!(
    "rs-{}-{}-{}",
    std::process::id(),
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos(),
    ID.fetch_add(1, Ordering::Relaxed)
  )
}
const T: u32 = 5000;

#[tokio::test]
async fn close_does_not_wait_for_an_unpolled_read() {
  let name = endpoint();
  let listener = Server::listen(&name, T).await.unwrap();
  let (peer, client) = tokio::join!(listener.accept(T), Connection::connect(&name, T));
  let (peer, _client) = (peer.unwrap(), client.unwrap());
  let read = peer.receive(1, T);
  tokio::pin!(read);
  assert!(futures_util::poll!(&mut read).is_pending());
  tokio::time::timeout(Duration::from_millis(250), peer.close_async())
    .await
    .expect("close cannot depend on this task polling read");
  assert_eq!(read.await.unwrap_err().code, "CLOSED");
}

#[cfg(windows)]
fn raw_client(name: &str) -> std::fs::File {
  std::fs::OpenOptions::new()
    .read(true)
    .write(true)
    .open(format!(r"\\.\pipe\taunicorn.private.{name}"))
    .unwrap()
}

#[cfg(windows)]
#[test]
fn private_listener_rejects_remote_clients() {
  use std::{os::windows::io::AsRawHandle, ptr::null_mut};
  use windows_sys::Win32::System::Pipes::{GetNamedPipeInfo, PIPE_REJECT_REMOTE_CLIENTS};

  let name = endpoint();
  let _listener = Server::listen_sync(&name, T).unwrap();
  let client = raw_client(&name);
  let mut flags = 0;
  // SAFETY: the connected handle and output word live through this call.
  let ok = unsafe {
    GetNamedPipeInfo(client.as_raw_handle(), &mut flags, null_mut(), null_mut(), null_mut())
  };
  assert_ne!(ok, 0, "{}", std::io::Error::last_os_error());
  assert_ne!(flags & PIPE_REJECT_REMOTE_CLIENTS, 0);
}

#[cfg(windows)]
#[tokio::test]
async fn rejected_open_skips_the_background_drain() {
  use crate::compliance::{self, AdmissionError, IpcCompliancePolicyEngine};
  use interprocess::local_socket::traits::tokio::Listener as _;
  use tokio::io::{AsyncReadExt, AsyncWriteExt};

  let name = endpoint();
  let server = compliance::listen(&name).await.unwrap();
  let _unread = raw_client(&name);
  let mut stuck = server.accept().await.unwrap();
  stuck.write_all(b"unread").await.unwrap();
  drop(stuck); // Deliberately occupy interprocess's drain outside the transport.
  let deny = IpcCompliancePolicyEngine { max_connections: 0, ..Default::default() };
  let err = compliance::connect(&name, &deny).await.err().unwrap();
  assert_eq!(err.downcast_ref(), Some(&AdmissionError::StreamQuotaExceeded));
  let mut rejected = server.accept().await.unwrap();
  let n = tokio::time::timeout(Duration::from_secs(2), rejected.read(&mut [0])).await;
  assert_eq!(n.unwrap().unwrap(), 0);
}

#[cfg(windows)]
#[test]
fn unread_pipe_cannot_delay_another_connections_eof() {
  let name = endpoint();
  let server = Server::listen_sync(&name, T).unwrap();
  let _unread = Connection::connect_sync(&name, T).unwrap();
  let stuck = server.accept_sync(T).unwrap();
  let reader = Connection::connect_sync(&name, T).unwrap();
  let other = server.accept_sync(T).unwrap();
  stuck.send_sync(&[1; 65536], T).unwrap();
  drop(stuck);
  other.send_sync(b"x", T).unwrap();
  assert_eq!(reader.receive_sync(1, T).unwrap(), b"x");
  other.close();
  assert!(reader.receive_sync(1, 1500).unwrap().is_empty());
}

#[cfg(windows)]
#[test]
fn unread_pipe_does_not_keep_writer_alive() {
  check_unread_writer(false);
  check_unread_writer(true);
}

#[cfg(windows)]
fn check_unread_writer(blocked: bool) {
  use std::{io::Write, time::Instant};
  use windows_sys::Win32::Foundation::{
    ERROR_BROKEN_PIPE, ERROR_NO_DATA, ERROR_PIPE_NOT_CONNECTED,
  };

  let name = endpoint();
  let listener = Server::listen_sync(&name, T).unwrap();
  // A raw client avoids Tokio's automatic read-ahead. Never drain the server's data.
  let mut client = raw_client(&name);
  client.write_all(&[1]).unwrap();
  let writer = listener.accept_sync(T).unwrap();
  if blocked {
    assert_eq!(writer.send_sync(&vec![3; 1024 * 1024], 100).unwrap_err().code, "TIMEOUT");
    assert_eq!(writer.send_sync(b"x", T).unwrap_err().code, "CLOSED");
  } else {
    writer.send_sync(b"unread", T).unwrap();
    writer.close();
  }
  let start = Instant::now();
  loop {
    if let Err(e) = client.write_all(&[2]) {
      assert!(
        matches!(
          e.raw_os_error().map(|n| n as u32),
          Some(ERROR_BROKEN_PIPE | ERROR_NO_DATA | ERROR_PIPE_NOT_CONNECTED)
        ),
        "{e}"
      );
      break;
    }
    assert!(start.elapsed() < Duration::from_secs(2), "writer still connected without a drain");
    std::thread::sleep(Duration::from_millis(10));
  }
}

#[test]
fn invalid_deadline_precedes_closed_state() {
  let name = endpoint();
  let listener = Server::listen_sync(&name, T).unwrap();
  let client = Connection::connect_sync(&name, T).unwrap();
  let _peer = listener.accept_sync(T).unwrap();
  listener.close();
  client.close();
  assert_eq!(listener.accept_sync(0).err().unwrap().code, "INVALID_ARGUMENT");
  assert_eq!(client.send_sync(&[], 0).unwrap_err().code, "INVALID_ARGUMENT");
  assert_eq!(client.receive_sync(1, 0).unwrap_err().code, "INVALID_ARGUMENT");
}

#[tokio::test]
async fn queued_read_defers_buffer_reservation() {
  let name = endpoint();
  let listener = crate::Server::listen_private(&name).await.unwrap();
  let (peer, client) = tokio::join!(listener.accept(), crate::Connection::connect_private(&name));
  let (peer, _client) = (peer.unwrap(), client.unwrap());
  let first = peer.read_bytes(1);
  tokio::pin!(first);
  assert!(futures_util::poll!(&mut first).is_pending());
  // Capacity overflow is a deterministic tripwire: the queued call must not allocate.
  let queued = peer.read_bytes(usize::MAX);
  tokio::pin!(queued);
  assert!(futures_util::poll!(&mut queued).is_pending());
  peer.close();
  assert!(queued.await.is_err());
}

#[test]
fn sync_roundtrip() {
  let name = endpoint();
  assert_eq!(Server::listen_sync("../bad", T).err().unwrap().code, "INVALID_ARGUMENT");
  let s = Server::listen_sync(&name, T).unwrap();
  let client = Connection::connect_sync(&name, T).unwrap();
  let peer = s.accept_sync(T).unwrap();
  s.close();
  client.send_sync(b"x", T).unwrap();
  assert_eq!(peer.receive_sync(1, T).unwrap(), b"x");
  peer.close();
  assert!(client.receive_sync(1, T).unwrap().is_empty());
}

#[tokio::test]
async fn limits_deadlines_and_close() {
  let name = endpoint();
  assert_eq!(Server::listen_sync(&name, T).err().unwrap().code, "RUNTIME");
  let s = Server::listen(&name, T).await.unwrap();
  assert_eq!(s.accept(0).await.err().unwrap().code, "INVALID_ARGUMENT");
  assert_eq!(s.accept(10).await.err().unwrap().code, "TIMEOUT");
  let (a, b) = tokio::join!(s.accept(T), Connection::connect(&name, T));
  let (a, b) = (a.unwrap(), b.unwrap());
  assert_eq!(a.receive(65537, T).await.unwrap_err().code, "INVALID_ARGUMENT");
  assert_eq!(a.receive(1, 5).await.unwrap_err().code, "TIMEOUT");
  let (r1, r2, w1, w2) =
    tokio::join!(a.receive(1, T), b.receive(1, T), a.send(b"a", T), b.send(b"b", T));
  w1.unwrap();
  w2.unwrap();
  assert_eq!(r1.unwrap(), b"b");
  assert_eq!(r2.unwrap(), b"a");
  let (r, queued, _, pending, _) = tokio::join!(
    a.receive(1, T),
    a.receive(1, T),
    async {
      tokio::time::sleep(Duration::from_millis(10)).await;
      a.close_async().await;
    },
    s.accept(T),
    async {
      tokio::time::sleep(Duration::from_millis(10)).await;
      s.close_async().await;
    }
  );
  for err in [r.err(), queued.err(), pending.err()] {
    assert_eq!(err.unwrap().code, "CLOSED");
  }
  a.close();
  assert_eq!(a.send(&[], T).await.unwrap_err().code, "CLOSED");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mixed_concurrent_senders() {
  let name = endpoint();
  let server = Server::listen(&name, T).await.unwrap();
  let worker = std::thread::spawn(move || {
    let c = Connection::connect_sync(&name, T).unwrap();
    let mut bytes = Vec::new();
    while bytes.len() < 8192 {
      let part = c.receive_sync(4096, T).unwrap();
      assert!(!part.is_empty());
      bytes.extend(part);
    }
    bytes
  });
  let c = server.accept(T).await.unwrap();
  let (x, y) = tokio::join!(c.send(&[1; 4096], T), c.send(&[2; 4096], T));
  x.unwrap();
  y.unwrap();
  let bytes = tokio::task::spawn_blocking(move || worker.join().unwrap()).await.unwrap();
  assert_ne!(bytes[0], bytes[4096]);
  assert!(bytes.chunks(4096).all(|p| p.iter().all(|x| *x == p[0])));
}
#[tokio::test]
async fn cancelled_partial_send_cannot_be_replayed() {
  let name = endpoint();
  let server = Server::listen(&name, T).await.unwrap();
  let (left, right) = tokio::join!(server.accept(T), Connection::connect(&name, T));
  let (left, right) = (left.unwrap(), right.unwrap());
  let payload = vec![3; 16 * 1024 * 1024];
  {
    let send = left.send(&payload, T);
    tokio::pin!(send);
    tokio::select! {
      result = &mut send => panic!("expected a blocked writer: {result:?}"),
      byte = right.receive(1, T) => assert_eq!(byte.unwrap(), [3]),
    }
  }
  assert_eq!(left.send(&[4], T).await.unwrap_err().code, "CLOSED");
  right.close();
}
