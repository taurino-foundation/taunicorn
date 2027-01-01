# Security policy

Version 2.0.0 is a source candidate. There is no published support window or response-time commitment. See the [trust model](THREAT_MODEL.md) and [platform constraints](docs/SECURITY.md).

Do not file a public issue or include credentials, user data or private paths. Use the canonical repository's **Security → Report a vulnerability** option if available. If absent, ask a maintainer for a verified private contact without disclosing details. A working private intake channel must be confirmed before release.

In private, include the revision, operating system, architecture, interpreter versions, required privileges, a minimal reproducer with synthetic data, expected and actual behavior, impact and mitigations. The maintainer should reproduce in isolation, record affected builds, coordinate disclosure, add regression tests and issue a new version. Never overwrite published artifacts.
