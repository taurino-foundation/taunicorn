# Delivering Taunicorn

**Continuous delivery, not continuous deployment.** A passing staging run is evidence for one set of archives, not permission to publish or to deploy an IPC service. Package versions are independent across registries. See [the remediation report](../COMPLIANCE_AUDIT_REMEDIATION.md) for the historical discrepancy and [the IPC audit](../COMPLIANCE_AUDIT.md) for runtime acceptance limits. Staging means an isolated consumer installation, not a second registry or public IPC service.

| Distribution | Staging unit | Consumer test |
| --- | --- | --- |
| Rust | One `.crate` and Cargo's captured upload metadata | Isolated consumer against the candidate and an earlier non-yanked registry archive |
| Python | One source archive and four wheels (`cp310-abi3`) | Install the exact downloaded archive; test the sdist on 3.10 and wheels on 3.10–3.14 |
| Node.js | One tarball with Linux GNU x64, Windows MSVC x64, macOS Intel and macOS ARM64 bindings | AVA on Node 22/24/26; offline install and duplex smoke on Node 20.0.0; installed ESM, CommonJS and TypeScript entry points |

## From pull request to registry

1. Run the quality and security checks. JavaScript platform builds are independent; assembly waits for all four, and production waits for the AVA and staging consumers. Rust and Python keep their build and test order. The quality interop job runs a Python server and separate Node client and checks both directions plus shutdown. A stream chunk need not match a message boundary.
2. On `main`, seal archives with `scripts/ci/artifacts.py`. Its SHA-256 inventory rejects changed, missing, or extra files. `release_sbom.py` verifies the project license texts, produces CycloneDX 1.5 and SPDX 2.3, and validates both against checksum-pinned schemas using the locked `sbom` dependency group. Staging and production compare the two retained sidecars against the downloaded subject digest. The sidecars are not included in the distribution upload. Checksums establish byte identity, not publisher identity or reproducibility.
3. **Rust and npm:** an explicit `workflow_dispatch` on `main` needs `publish=true` and the exact version. That dispatch builds and tests its own archive; the production job downloads the **same immutable artifact ID** as staging, without repacking or running candidate code. **PyPI:** provide the complete successful push run's `staging_run_id` and an existing `release_tag=v<VERSION>` on the same `main` commit. Production promotes that attempt's five tested files, not a new build. An npm partial rerun may retain earlier native inputs for the same commit. For release acceptance use a full run; if artifacts expire, repeat complete staging and review.
4. Authorization and the protected publish job both check the current independent Environment review policy. This also covers a publish-only rerun. The reviewer checks the commit, attempt, package version, target set, hashes, SBOMs and unresolved exceptions. Each registry path rejects an existing version before upload. After publication compare the crates.io index SHA-256, all five PyPI archive SHA-256 values (not their PEP 740 sidecars), or npm `dist.integrity` SHA-512 with staging. If a publish result is ambiguous, reconcile actual registry contents before any retry.

The checkout npm package is `private`; packaging removes `private` and excludes build scripts and dev dependencies. Linux produces TypeScript declarations. The packer uses the same bytes for ESM (`.d.ts`) and CommonJS (`.d.cts`). There are no platform packages or browser fallbacks. The package inventory does not prove static linkage, and package license declarations do not replace attribution review.

## Maintainer setup

- Keep `PRODUCTION_DELIVERY_ENABLED` disabled. Merge only after review, then run complete non-publishing workflows and retain their run IDs, attempts, hashes and per-target results. The staging environment has no registry access.
- Restrict `crates-io`, `pypi` and `npm` to the intended production refs (`main` for the current workflows). Configure independent required reviewers, prevent self-review, and disable admin bypass. Protect workflow changes with branch review and required checks. If these Environment controls are unavailable, keep production disabled.
- For npm, verify ownership and the exact [Trusted Publisher](https://docs.npmjs.com/trusted-publishers/) mapping: `taunicorn`, `taurino-foundation/taunicorn`, `publish-js.yml.yml`, Environment `npm`. The current OIDC job requires direct publish permission and does not use npm tokens. A new name may require separately approved bootstrap; even `npm stage publish` can create a public placeholder. Do not use it as a readiness probe or publish platform packages.
- Configure crates.io and PyPI trusted publishing separately. The production variable applies to all three registries; it does not confer reviewer approval or registry ownership. Confirm trust bindings and use an unpublished version.
- Subscribe to failed release runs and security alerts. Verify delivery with a non-production drill. Archive the run ID, package version, hashes, relevant lockfiles, test results and decisions beyond runner retention under a policy approved by the maintainers. Record binary linkage, third-party notices and rollback verification separately. Do not store credentials or IPC payloads in those records.

## Failure and recovery

Before publication, discard an unqualified candidate without affecting the registry. After publication, pause further releases and identify the last known usable release by digest. Recreate a fresh consumer from the verified archive and lockfile; check import, duplex traffic, close and timeout before rollout. Review the risks of older packages; a rollback drill is not a security recommendation. Yank/deprecation or dist-tag changes require separate authority and do not recall downloaded copies. Publish any repair under a new version.
