# Troubleshooting

| Symptom | Check | Resolution |
| --- | --- | --- |
| `ACCESS_DENIED` on Unix | `id -u`, `umask`, `printf '%s\n' "$XDG_RUNTIME_DIR"` and directory permissions | Use a short `0700` directory beneath safe ancestors, `umask 077`, same path and account. Linux requires `/proc/self/fd`. Do not use `/tmp` or weaken checks. |
| `ACCESS_DENIED` on macOS despite mode `0700` | Inspect each ancestor with `ls -ldne`, including the home directory. | Ask for a dedicated private directory under an ACL-free, trusted parent. Do not strip the home ACL. The [hosted job](.github/workflows/ci.yml) creates a disposable directory outside the home tree. |
| FreeBSD stops after the installed npm check | Compare `target/tools/bin/maturin --version` with `[build-system]` in `pyproject.toml` and the sdist hash in `uv.lock`. | Use the [FreeBSD job](.github/workflows/ci.yml) to build the locked backend with SBOM support. Call it by path: activating the pip-less tool environment masks the system Python needed for `pip --python`. Keep the clean wheel consumer separate. Do not relax the version check to match `pkg`. |
| Installed npm test resolves the checkout | Check that `node target/consumer/installed.mjs` runs inside a consumer with its own `node_modules/taunicorn`. | Use a new directory with a differently named consumer manifest. Install the exact tarball, not a workspace link. See [consumer checks](docs/ARTIFACTS.md). |
| `IO` on listen or connect | Wrong endpoint, occupied name, stale socket or unavailable listener | Wait for `ready`. Use a fresh name and retire stale directories offline. |
| `TIMEOUT` | No peer, wrong mode, occupied pipe or blocked event loop | Ensure the other process runs. Never replay a possibly partial write. |
| `LIMIT` or stuck shutdown | Concurrent admission, unconsumed futures or queued copies | Stop producers, signal close, settle outstanding tasks and release all references. |
| `RUNTIME` | Missing asyncio loop or blocking Rust call inside Tokio | Use async calls under the correct runtime or move blocking work to a separate thread. |
| Missing extension | Wrong ABI, host or checkout, or stale development binary | Compare `node -p process.versions.napi` and `uv run --no-sync python -I -c "import _taunicorn; print(_taunicorn.__file__)"` with the build. Use a clean checkout. |
| Candidate drift | Modified manifest, lock, line endings or archived note | Review the diff against the committed inputs. Recreate an authorized proposal; do not bless an unexplained checksum. |
| CI or strict inventory fails | Read the named job and JSON blockers | Follow [the release guide](RELEASING.md); local integrity alone cannot authorize publication. |
