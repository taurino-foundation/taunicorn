# Contributing to Taunicorn

Use [the development guide](DEVELOPMENT.md) to create a short-lived branch. Start with a failing test that isolates the behavior. Keep unrelated dependency upgrades out of the change. Document public behavior in English; update all bindings, stubs, declarations, the contract and examples together. Add a [change note](.changes/README.md) for user-visible changes.

Use a conventional title such as `fix(ipc): preserve the first client on a busy pipe`. In a pull request describe the user impact, platforms actually tested, verification commands, benchmark conditions and outstanding risks. Request review from a runtime maintainer for safety or concurrency changes. Do not submit generated environments, access tokens, logs containing private paths or unreviewed binaries.

By contributing original code you agree to offer it under `MIT OR Apache-2.0` unless explicitly agreed otherwise. Identify any third-party material, its origin and applicable license. Follow the [code of conduct](CODE_OF_CONDUCT.md) and [security reporting policy](SECURITY.md).
