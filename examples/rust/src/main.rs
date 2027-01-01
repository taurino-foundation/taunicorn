// SPDX-License-Identifier: MIT OR Apache-2.0
use std::{error::Error, process::ExitCode, thread};
use taunicorn::bindings::{Connection, IpcError, Server};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const IO_MS: u32 = 5000;
const ACCEPT_MS: u32 = 30000;

// A read need not fill its buffer. Never read beyond the expected frame.
fn consume<'a>(remaining: &'a [u8], part: &[u8]) -> Result<&'a [u8]> {
  if part.is_empty() {
    return Err("unexpected EOF".into());
  }
  remaining.strip_prefix(part).ok_or_else(|| "unexpected message".into())
}

fn run_sync(role: &str, name: &str, mut expected: &[u8]) -> Result<()> {
  let peer = if role == "server" {
    let listener = Server::listen_sync(name, IO_MS)?;
    println!("ready");
    let accepted = listener.accept_sync(ACCEPT_MS);
    listener.close();
    accepted?
  } else {
    Connection::connect_sync(name, IO_MS)?
  };

  let result = thread::scope(|scope| -> Result<()> {
    let writer = scope.spawn(|| peer.send_sync(role.as_bytes(), IO_MS));
    while !expected.is_empty() {
      let part = peer.receive_sync(expected.len().min(2) as u32, IO_MS)?;
      expected = consume(expected, &part)?;
    }
    writer.join().map_err(|_| "writer panicked")??;
    if role == "client" {
      peer.send_sync(b"!", IO_MS)?;
      if !peer.receive_sync(1, IO_MS)?.is_empty() {
        return Err("expected EOF".into());
      }
    }
    Ok(())
  });
  peer.close();
  result
}

#[tokio::main(flavor = "current_thread")]
async fn run_async(role: &str, name: &str, mut expected: &[u8]) -> Result<()> {
  let peer = if role == "server" {
    let listener = Server::listen(name, IO_MS).await?;
    println!("ready");
    let accepted = listener.accept(ACCEPT_MS).await;
    listener.close_async().await;
    accepted?
  } else {
    Connection::connect(name, IO_MS).await?
  };

  let result = async {
    let reader = async {
      while !expected.is_empty() {
        let part = peer.receive(expected.len().min(2) as u32, IO_MS).await?;
        expected = consume(expected, &part)?;
      }
      Ok::<_, Box<dyn Error>>(())
    };
    let (read, sent) = tokio::join!(reader, peer.send(role.as_bytes(), IO_MS));
    sent?;
    read?;
    if role == "client" {
      peer.send(b"!", IO_MS).await?;
      if !peer.receive(1, IO_MS).await?.is_empty() {
        return Err("expected EOF".into());
      }
    }
    Ok(())
  }
  .await;
  peer.close_async().await;
  result
}

fn main() -> ExitCode {
  let args: Vec<_> = std::env::args().skip(1).collect();
  let [mode, role, name] = args.as_slice() else {
    eprintln!("usage: taunicorn-example sync|async server|client NAME");
    return ExitCode::FAILURE;
  };
  let (other, expected): (_, &[u8]) = match role.as_str() {
    "server" => ("client", b"client!"), // Wait for the client's acknowledgement before close.
    "client" => ("server", b"server"),
    _ => return fail("expected server or client"),
  };
  let result = match mode.as_str() {
    "sync" => run_sync(role, name, expected),
    "async" => run_async(role, name, expected),
    _ => return fail("expected sync or async"),
  };
  if let Err(err) = result {
    if matches!(err.downcast_ref::<IpcError>(), Some(IpcError { code: "TIMEOUT" })) {
      return fail(&format!("{role}: TIMEOUT (deadline exceeded; not retrying)"));
    }
    return fail(&format!("{role}: {err}"));
  }
  println!("received {other}");
  ExitCode::SUCCESS
}

fn fail(message: &str) -> ExitCode {
  eprintln!("{message}");
  ExitCode::FAILURE
}
