// SPDX-License-Identifier: MIT OR Apache-2.0
const TARGETS: &[&str] = &[
  "aarch64-apple-darwin",
  "x86_64-apple-darwin",
  "aarch64-pc-windows-msvc",
  "x86_64-pc-windows-msvc",
  "x86_64-unknown-freebsd",
  "x86_64-unknown-linux-gnu",
];

fn main() {
  let target = std::env::var("TARGET").expect("Cargo TARGET");
  if !TARGETS.contains(&target.as_str()) {
    panic!("taunicorn: unsupported target {target}; expected one of {}", TARGETS.join(", "));
  }
}
