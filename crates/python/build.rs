use std::{env, fs, path::PathBuf};

fn main() -> std::io::Result<()> {
  // Maturin maps OUT_DIR into the wheel without renaming bindings/python.
  let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
  for file in ["__init__.py", "__init__.pyi", "_taunicorn.pyi", "py.typed"] {
    let source = format!("../../bindings/python/{file}");
    println!("cargo:rerun-if-changed={source}");
    fs::copy(source, out.join(file))?;
  }
  // PEP 561 discovery also needs a stub package for the top-level native module.
  let stubs = out.join("_taunicorn-stubs");
  fs::create_dir_all(&stubs)?;
  fs::copy(out.join("_taunicorn.pyi"), stubs.join("__init__.pyi"))?;
  Ok(())
}
