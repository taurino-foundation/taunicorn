fn main() {
  let target = std::env::var("TARGET").expect("Cargo target");
  match target.as_str() {
    "aarch64-apple-darwin"
    | "x86_64-apple-darwin"
    | "aarch64-pc-windows-msvc"
    | "x86_64-pc-windows-msvc"
    | "x86_64-unknown-freebsd"
    | "x86_64-unknown-linux-gnu" => napi_build::setup(),
    _ => panic!("unsupported Node target: {target}"),
  }
}
