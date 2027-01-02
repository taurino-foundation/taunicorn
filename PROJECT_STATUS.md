# Taunicorn 2.0.0 · acceptance status

[Acceptance report and revision-specific evidence](audit/reports/FINAL_PROJECT_ACCEPTANCE.md)

| Scope | Status | Evidence |
| --- | --- | --- |
| Baseline | GREEN | `44d1770` restored from the verified follow-up bundle; upstream `main` at `c78ae3f`. |
| Candidate and package name | GREEN | `python -I scripts/release.py candidate` verified the archived version and locks. An [installed consumer](tests/installed.mjs) loaded both module formats from `taunicorn` on all six targets. |
| Hosted build and IPC | GREEN | [Native checks 53271283689](https://github.com/taurino-foundation/taunicorn/actions/runs/53271283689) at `056113d`: seven jobs passed. All [six targets](COMPATIBILITY.md) checked four archives and exercised installed npm and wheel packages. FreeBSD ran in a VM. WSL is [separate](HANDOVER.md). |
| Distribution checks | RED | [macOS and FreeBSD path flags](SECURITY_AUDIT.md), private npm and single-host tarballs prevent release. Strict staging rejects the private candidate. [Windows reproducibility](docs/ARTIFACTS.md) applies to a controlled pair at `1774537` only. |
| Security and licensing | YELLOW | [Evidence matrix](audit/EU_DE_MATRIX.md) and [input review](COMPLIANCE_AUDIT.md). Private reporting is disabled; cross-account, rights and provenance reviews remain open. |
| Public npm release | BLOCKED | `npm whoami` succeeded after an earlier E401. Anonymous lookups for `taunicorn` and version `2.0.0` returned 404, not proof of ownership. Independent authorization is missing. The [release gates](.changes/blockers.json) and private guard remain in force. |
