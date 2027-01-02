# Release preparation and recovery

The active candidate is **2.0.0**. It is not a published release. `scripts/release.py` is the entry point; do not run a mutating Covector or npm version command on the checkout. This project accepts stable `MAJOR.MINOR.PATCH` only, with identical numeric spelling for SemVer and PEP 440. Reject pre-releases, local versions and leading zeros until both mappings have tests. Breaking changes require major, compatible features minor and compatible fixes patch. The highest requested change applies to the whole set.

## Registry identity

The npm name is `taunicorn`, not an organization-scoped alias. A registry 404 does not reserve the name. An organization role alone does not grant publishing rights to an unscoped package. Do not infer publication of this version from older `taunicorn` packages on PyPI or crates.io. The lockstep version describes the source candidate, not the state of each registry.

## Review a candidate

1. Install the pinned tools with [the development procedure](DEVELOPMENT.md). Run `python -I scripts/release.py validate` and `python -I scripts/release.py plan`. With no pending notes, these check the archived candidate and propose nothing. `python -I scripts/release.py candidate` verifies the archive, exact dependency pins, lock and manifest hashes, bump, note coverage and changelog sections. Historical hashes describe file bytes, not permission to publish.
2. For a new release, add reviewed LF change notes under `.changes/` as [documented](.changes/README.md). Run `python -I scripts/release.py prepare --out target/proposal` once in a new directory. Covector 0.13.2 consumes copies and updates the three public logs; the adapter handles the private JS crate, exact Cargo edges, example, benchmark and test package. The Python version comes from Cargo. Review `python -I scripts/release.py candidate --out target/proposal` and `git diff --no-index CHANGELOG.md target/proposal/CHANGELOG.md` (exit 1 means a difference). Compare every `outputs` entry and all notes. Keep prior archives intact.
3. Transfer reviewed outputs and the new `.changes/archive/<version>/` to a release branch, moving only consumed notes out of the active set. Confirm hashes again after checkout. Run all native jobs and [package checks](docs/ARTIFACTS.md) from that commit. Collect unsigned inventories, compare independent builds and require a reviewed per-artifact SBOM, provenance and rights evidence. Record any path or binary differences. Do not retag an existing commit.
4. Check `python -I scripts/release.py readiness`. It must fail while [blockers](.changes/blockers.json) remain or npm is private. The `changes` workflow validates PR inputs; `release-preview` needs pending notes for a new proposal. `quality` and the three `publish-*` workflow files stage test outputs only. `readiness` requests strict verification. No workflow grants write permissions or publishes simply because there are no pending notes.

## Authorized releases only

After explicit approval, check the exact revision with `git rev-parse HEAD`, `git status --porcelain`, `git tag --list v2.0.0` and `gh release view v2.0.0`. Stop on an existing tag, mismatched digest, unverified owner or inconclusive registry response. After approval a maintainer can create a **new** signed tag with `git tag -s v2.0.0 -m "Taunicorn 2.0.0"` and inspect `git tag -v v2.0.0`. Sharing that tag, signing packages and publishing each registry require separate authorization. Use a protected release environment; never put tokens in repository files or logs. No publishing credentials are needed to build or test.

| Registry | Check before resuming | Recovery after partial success |
| --- | --- | --- |
| crates.io | `cargo info taunicorn@2.0.0`; compare the downloaded crate digest with the approved inventory. | Skip an identical immutable version. Coordinate a yank for unsafe versions only with approval; publish a corrected version. |
| PyPI | Inspect `python -m pip index versions taunicorn` in a pip-enabled environment and match every file digest on the project release page. | Resume only missing approved filenames. Never reuse an existing filename for changed bytes. Consider an authorized yank and a patch release. |
| npm | `npm view taunicorn@2.0.0 dist.integrity dist.tarball` and `npm dist-tag ls taunicorn`. | Verify the full platform set and integrity before promotion. With approval, move the tag back to a known good version and deprecate the bad one. Use a new version for corrections. |
| GitHub | `gh release view v2.0.0 --json tagName,assets,isDraft` and `git tag -v v2.0.0`. | Compare checksums, resume missing assets only, and document errata. Never replace an unrelated tag or silently change its contents. |

On any failure stop downstream promotion. Preserve logs, hashes and the exact source revision; distinguish network/authentication errors from absence. Roll back deployments to a previously verified artifact, revert source by a new reviewed commit and prepare a synchronized correction. Never force-push or rewrite public history.
