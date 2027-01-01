// SPDX-License-Identifier: MIT OR Apache-2.0
use std::{
  error::Error,
  io::{self, Read, Write},
  time::Instant,
};
use taunicorn::bindings::{Connection, Server};

const MS: u32 = 5000;
type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn gate(label: &str) -> Result<()> {
  println!("{label} {}", std::process::id());
  io::stdout().flush()?;
  let mut byte = [0];
  io::stdin().read_exact(&mut byte)?;
  if byte != *b"!" {
    return Err("invalid control byte".into());
  }
  Ok(())
}

fn main() -> Result<()> {
  let args: Vec<_> = std::env::args().skip(1).collect();
  let [mode, role, name, size, warmup, count] = args.as_slice() else {
    return Err("expected mode role endpoint size warmup iterations".into());
  };
  let size: usize = size.parse()?;
  let warmup: usize = warmup.parse()?;
  let count: usize = count.parse()?;
  let server = role == "server";
  let mut data: Vec<u8> = (0..size).map(|i| i as u8).collect();
  let mut sends = Vec::with_capacity(count);
  let mut receives = Vec::with_capacity(count);
  let mut trips = Vec::with_capacity(count);

  // Keep the same timing boundaries without entering Tokio for sync calls.
  macro_rules! trial {
    ($listen:ident, $accept:ident, $connect:ident, $send:ident, $receive:ident, $close:ident $(, $wait:ident)?) => {{
      macro_rules! call {
        ($operation:expr) => { $operation$(.$wait)? };
      }
      let start = Instant::now();
      let listener = if server { Some(call!(Server::$listen(name, MS))?) } else { None };
      let listen = start.elapsed().as_nanos();
      gate("ready")?;
      let start = Instant::now();
      let peer = match &listener {
        Some(s) => call!(s.$accept(MS))?,
        None => call!(Connection::$connect(name, MS))?,
      };
      let open = start.elapsed().as_nanos();
      let mut batch = Instant::now();
      for i in 0..warmup + count {
        if i == warmup {
          batch = Instant::now();
        }
        data[..4].copy_from_slice(&(i as u32).to_le_bytes());
        let start = Instant::now();
        if !server {
          call!(peer.$send(&data, MS))?;
        }
        let sent = start.elapsed().as_nanos();
        let mut frame = call!(peer.$receive(size.min(65536) as u32, MS))?;
        if frame.is_empty() {
          return Err("unexpected EOF".into());
        }
        while frame.len() < size {
          let part = call!(peer.$receive((size - frame.len()).min(65536) as u32, MS))?;
          if part.is_empty() {
            return Err("unexpected EOF".into());
          }
          frame.extend_from_slice(&part);
        }
        let trip = start.elapsed().as_nanos();
        if frame != data {
          return Err("corrupt frame".into());
        }
        if server {
          call!(peer.$send(&frame, MS))?;
        } else if i >= warmup {
          sends.push(sent);
          receives.push(trip - sent);
          trips.push(trip);
        }
      }
      let elapsed = batch.elapsed().as_nanos();
      // Both workers must finish reading before either closes the byte stream.
      gate("exchanged")?;
      let start = Instant::now();
      call!(peer.$close());
      let close = start.elapsed().as_nanos();
      if let Some(s) = listener {
        let start = Instant::now();
        call!(s.$close());
        let stop = start.elapsed().as_nanos();
        println!(r#"{{"listen":[{listen}],"accept":[{open}],"close_peer":[{close}],"close_server":[{stop}]}}"#);
      } else {
        println!(r#"{{"connect":[{open}],"close_client":[{close}],"send":{sends:?},"receive":{receives:?},"round_trip":{trips:?},"elapsed_ns":{elapsed}}}"#);
      }
      Ok(())
    }};
  }
  match mode.as_str() {
    "sync" => trial!(listen_sync, accept_sync, connect_sync, send_sync, receive_sync, close),
    "async" => tokio::runtime::Builder::new_current_thread()
      .enable_all()
      .build()?
      .block_on(async { trial!(listen, accept, connect, send, receive, close_async, await) }),
    _ => Err("invalid mode".into()),
  }
}
