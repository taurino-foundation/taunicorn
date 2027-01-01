# Development from a fresh checkout

Start with Git, rustup, a system C toolchain/linker, CPython 3.14 on `PATH` as `python`, uv, Node.js 24 and npm. Use Bash (Git Bash on Windows). Run in the repository root. Do not reuse another project's virtual environment or set compiler wrapper variables. The Cargo workspace and uv project share a root, not a dependency resolver. The example and benchmark are independent Cargo consumers.

## Build and verify

On Unix create a short private directory and set `umask 077` as shown in [the quick start](README.md). Use one shell for the commands below. From a clean checkout, before creating any `.node` files:

```sh
python -I scripts/release.py verify-yarn
python -I scripts/build_dist.py --out target/check
python -I scripts/release.py validate
uv lock --check
uv sync --locked --no-install-project
uv pip install --no-deps target/check/dist/*.whl
cargo fmt --all --check
cargo test --locked --workspace
cargo clippy --locked --workspace --all-features --all-targets -- -D warnings
cargo build --manifest-path examples/rust/Cargo.toml --locked --target-dir target/examples-rust
uv run --no-sync ruff check bindings/python tests scripts examples/python benchmark
uv run --no-sync python -I -m pytest -q -ra
uv run --no-sync python -I -m mypy.stubtest taunicorn _taunicorn
uv run --no-sync python -I -m mypy --strict tests/type_contract.py examples/python/duplex.py tests/examples.py benchmark/python/worker.py
uv run --no-sync python -I -m unittest discover -s tests -p 'test_*.py'
node .yarn/releases/yarn-4.18.1.cjs lint
node .yarn/releases/yarn-4.18.1.cjs typecheck
node .yarn/releases/yarn-4.18.1.cjs test
uv run --no-sync python -I tests/examples.py --timeouts
uv run --no-sync python -I benchmark/run.py --quick --out target/quick.json
```

The full unittest discovery includes a real isolated Covector preview and may need network access for package caches. [Archive verification](docs/ARTIFACTS.md) covers the separate npm consumer and the Rust peer. For ordinary source edits use [development builds](docs/USAGE.md). Rebuild both native extensions after a core change. Never mix a new wrapper with an old binary.

## Documentation

```sh
RUSTDOCFLAGS='-D warnings -D missing-docs' cargo doc --locked --workspace --no-deps
uv run --no-sync python -I scripts/reference.py --out target/reference
```

Read `target/doc/taunicorn/index.html`, `target/reference/python.html` and `target/reference/node.md`. The reference builder checks the installed Python classes, JavaScript loader and documentation comments in the TypeScript declarations. See [the ADR sources](docs/ADR-bindings.tex) and `docs/ADR-release.tex`. Run pdfLaTeX twice per source with `-no-shell-escape -interaction=nonstopmode -halt-on-error` and a fresh output directory; inspect logs and rendered pages before replacing PDFs.

## Git and review

Keep `main` intact. Check `git status --short --branch`, `git remote -v` and `git log -3 --oneline` privately. Create a topic branch with `git switch -c fix/reader-timeout`. Add a [change file](.changes/README.md), stage only reviewed paths, inspect `git diff --cached --check` and `git diff --cached --stat`, then use `git commit -m "fix(ipc): release a cancelled reader"`. Never include credentials in a remote URL or logs.

Only when authorized to share the branch: `gh auth status`, `gh pr list --state open`, `git push -u origin HEAD`, `gh pr create --draft --base main --fill`. Check the resulting PR with `gh pr view --comments` and `gh pr checks --watch`. Reviewers use `gh pr diff` and `gh pr review --comment --body "Please attach the native test logs."`. Inspect a failed run using `gh run list --limit 5` and `gh run view RUN_ID --log-failed` after replacing the ID. Fix forward with a new commit. Merge and release are separate approvals; see [releasing](RELEASING.md).
