// SPDX-License-Identifier: MIT OR Apache-2.0
//! Exercise the public API from a separate consumer crate.
use std::{sync::Arc, thread};
use taunicorn::bindings::{Connection, Server};

#[test]
fn concurrent_clients_keep_ownership_and_byte_order() {
  let name = format!(
    "pool-{}-{}",
    std::process::id(),
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
  );
  let listener = Arc::new(Server::listen_sync(&name, 5000).unwrap());
  let mut workers = Vec::new();
  for key in 1u8..=8 {
    let name = name.clone();
    let server = Arc::clone(&listener);
    workers.push(thread::spawn(move || {
      let client = Connection::connect_sync(&name, 5000).unwrap();
      let peer = server.accept_sync(5000).unwrap();
      client.send_sync(&[key; 47], 5000).unwrap();
      let mut data = Vec::new();
      while data.len() < 47 {
        let chunk = peer.receive_sync(7, 5000).unwrap();
        assert!(!chunk.is_empty() && chunk.len() <= 7);
        data.extend(chunk);
      }
      assert_eq!(data, vec![data[0]; 47]);
      peer.send_sync(&data[..1], 5000).unwrap();
      assert_eq!(client.receive_sync(1, 5000).unwrap(), [key]);
      client.close();
      peer.close();
      data[0]
    }));
  }
  let mut seen: Vec<_> = workers.into_iter().map(|w| w.join().unwrap()).collect();
  seen.sort_unstable();
  assert_eq!(seen, (1..=8).collect::<Vec<_>>());
  listener.close();
  assert_eq!(listener.accept_sync(1).err().unwrap().code, "CLOSED");
}
