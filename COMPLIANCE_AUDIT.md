# Distribution review checklist

This is an engineering checklist, not a declaration of legal compliance. `MIT OR Apache-2.0` denotes a choice for eligible project code. Preserve third-party grants, notices and modification history separately. Do not infer the ownership of a dependency from the root license.

For each candidate compare `LICENSE/` with the texts shipped in the Rust archive, sdist, wheel and npm tarball. Review vendored Yarn, generated scaffolding, linker inputs and every redistributable native component. Compare the dependency inventory with the actual linked and shipped files. Record source, version, checksum, license options, copyright attribution and any required NOTICE text. Resolve unknown rights before distribution. The local inventory is not a signed release SBOM.

## Evidence collected on 2027-01-02

The [Cargo input register](audit/cargo-license-inputs.json) covers the 58 registry sources in the workspace lock. Two extractions agreed. Reproduce with `cargo metadata --offline --locked --format-version 1` after fetching all targets: match each registry name/version to `Cargo.lock`, hash the cached `.crate` against its checksum and inventory the top-level licence, copyright, COPYING and NOTICE files by SHA-256. Do not publish raw metadata containing local paths. The example and benchmark locks introduced no different registry checksums. No top-level NOTICE filename was observed; nested notices, source headers, binaries, tool licences and linker inputs need separate review.

Five napi-rs crates lacked top-level texts in the unpacked inputs. Their recorded upstream Git revisions resolve to the same [napi-rs notice](docs/licenses/napi-rs-MIT.txt), SHA-256 `3f1ce66533302df3a32edbfdfc0b78f0dd34659e4c1f5817162e5ea3c2297215`. Verify each `vcs_commit` using `gh api "repos/napi-rs/napi-rs/contents/LICENSE?ref=$sha" -H 'Accept: application/vnd.github.raw+json' | sha256sum`. This is separate from the [template notice](docs/licenses/napi-template-MIT.txt). Preserving a file in this repository is not proof of inclusion in every archive.

For **either** project licence choice, keep upstream requirements distinct. In particular review `pyo3-async-runtimes` (Apache-2.0), `unicode-ident` (additional Unicode-3.0 terms), `target-lexicon` (LLVM exception), `libloading` (ISC) and the 0BSD inputs. Do not assume that choosing MIT for this project makes every linked object MIT. Check which components actually ship, both election paths, copyright and modification notices, vendored Yarn, generated content, OS runtime redistribution and artwork rights before approval.

The [Windows inventory](audit/evidence/windows-1774537.json) identifies the tested crate, npm tarball, sdist and wheel at `1774537`. The [CycloneDX file](audit/evidence/windows-1774537.cdx.json) covers 63 inventory components and is bound by `inventory_sha256`; the wheel's own SBOM reports 40. These counts describe different scopes and must not be added. [Archive checks](tests/packages.py) compare both project licence texts to actual archive bytes. No final signed, per-distribution SBOM, complete notice bundle or independent rights approval is claimed.

See the [EU and German matrix](audit/EU_DE_MATRIX.md), [generator provenance](docs/GENERATORS.md), [archive verification](docs/ARTIFACTS.md) and [release policy](RELEASING.md).
