// SPDX-License-Identifier: MIT OR Apache-2.0
//! Two-process example: start `peer server NAME`, then `peer client NAME`.
use std::io::{self, Write};
use taunicorn::bindings::{Connection, Server};

fn main() -> Result<(), Box<dyn std::error::Error>> {
  let args: Vec<_> = std::env::args().skip(1).collect();
  let [role, endpoint] = args.as_slice() else {
    return Err("usage: peer server|client NAME".into());
  };
  match role.as_str() {
    "server" => {
      let server = Server::listen_sync(endpoint, 5000)?;
      println!("ready");
      io::stdout().flush()?;
      let peer = server.accept_sync(10000)?;
      server.close();
      assert_eq!(peer.receive_sync(1, 5000)?, [255]);
      peer.send_sync(&[0], 5000)?;
      assert_eq!(peer.receive_sync(1, 5000)?, [1]);
      peer.close();
    }
    "client" => {
      let peer = Connection::connect_sync(endpoint, 5000)?;
      peer.send_sync(&[255], 5000)?;
      assert_eq!(peer.receive_sync(1, 5000)?, [0]);
      peer.send_sync(&[1], 5000)?;
      assert!(peer.receive_sync(1, 5000)?.is_empty());
      peer.close();
    }
    _ => return Err("expected server or client".into()),
  }
  Ok(())
}
