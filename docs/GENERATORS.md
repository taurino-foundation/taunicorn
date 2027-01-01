# Generator provenance and integration

The original comparison archives are migration evidence, not build dependencies or registry packages. Work from the checked-in source. The raw archives retain hidden configuration, demo exports and workflows separately; never run unreviewed publication jobs. The [path ledger](generator-map.json) records each original SHA-256, its baseline hash and the corresponding maintained entry point. A mapping describes responsibility, not byte equality with a modified file.

| Preserved input | SHA-256 |
| --- | --- |
| `main-before.bundle` | `49d4e8fc32b4fd4782541a5e6279419f923b2deb52d1ab55de65b529ac1a4365` |
| `original-assets.zip` | `79af8fe734bdec2fca1edc624ed359508bb6615ec8c04630396f299e79efa4dc` |
| `import-original.zip` | `741e77b952304814f2938d70ca78c800d40e9256145a69fecda44694e199d25b` |
| `generator-originals.zip` | `2135d2462e2cde6d9b6cdf2d967d5f19e7fcd5fa2830aaba340ea86e7c255d8d` |
| `taunicorn-cli-referenz-2026-12-28.zip` | `4729c26376316491dd548fd4dadadbe120130a94bcf9a54d59e5173ee60ff604` |

## Imported change notes

The imported `release-safety.md` and `rust-package-name.md` were non-English drafts, not the inputs consumed by the release adapter. The public change archive holds the revised English inputs and their hashes. The original, unmodified drafts remain in `import-original.zip` at their `.changes/` paths. The package keys and bump types were preserved; the text is not byte-identical. Verify the following SHA-256 digests when comparing the migration inputs:

| Original draft | SHA-256 |
| --- | --- |
| `.changes/release-safety.md` | `0a49316e85bd4a52965da985e6452e004686fcf9e93942f365022688aab34830` |
| `.changes/rust-package-name.md` | `a641d9a32853b3129333f905b6b1a72b7d71ff37ac73d151a05c0dde1b012933` |

## Reproduction

Use **fresh, separate output paths** and a disposable cache for each generator; never generate into this checkout. From an environment prepared as in [development](../DEVELOPMENT.md), set `OUT` to a new absolute scratch directory. On Windows use a native drive path. Run with the isolated cache, not the normal user profile.

```sh
export XDG_CACHE_HOME="$OUT/cache" LOCALAPPDATA="$OUT/cache"
uv run --no-sync maturin new -b pyo3 --mixed --name taunicorn "$OUT/py"
node .yarn/releases/yarn-4.18.1.cjs napi new "$OUT/node" --name taunicorn --min-node-api 10 --package-manager yarn --license 'MIT OR Apache-2.0' --targets 'x86_64-pc-windows-msvc,x86_64-unknown-linux-gnu,aarch64-apple-darwin,x86_64-unknown-freebsd' --enable-type-def --enable-github-actions --test-framework ava --no-interactive
```

The 2026-12-28 baseline used Maturin 1.17.1 and napi CLI 3.13.0. Its Yarn template revision was `319a409b35b1a89a9a8b9171358d35ce82fd4690`, the separate pnpm variant `8db2e53832615a8ac3a2ad69199d8fa676f3a2df`. The archive and its 236 manifest entries were verified. The actual rerun used Maturin 1.17.3 and napi CLI 3.13.0. No independent template Git HEAD was available from the fresh cache. Do not infer the rerun revision from a matching CLI. Compare `py/` to the mixed Maturin output and `node/` to the default napi output. Four of 35 files differed: the two CI files and both Node manifests. This comparison includes differences in options; it does not isolate a toolchain change.

## Integration boundaries

- Maturin's mixed layout is adapted to the existing `bindings/python` directory through the PyO3 build script. Its host build, tests, sdist and wheel jobs run through `ci.yml` and the Python staging workflow. Musl and additional generated platforms remain archived, not enabled. The generated registry job is retained only in the original archive.
- Node build, lint, test and staging use the root scripts and `ci.yml` via a distinct JavaScript workflow. The Node package deliberately contains only its host binary. Keep npm platform splitting and registry promotion blocked until the distribution layout is reviewed. The generated Yarn 4.19.0 CLI remains in the archive; this project verifies its existing 4.18.1 launcher. The [template notice](licenses/napi-template-MIT.txt) is separate from project licensing.
- Both staging workflows are read-only and use separate inputs and names. The original release jobs are **not** authorized alternatives to [the release controls](../RELEASING.md). The reference archive preserves the other generated variants and platform packages. They are not project packages, active workflows or evidence of platform support.