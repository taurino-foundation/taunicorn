# Taunicorn — Rust changelog

## [2.0.0]

- Start the synchronized release line across all language packages.
- Replace the unrestricted transport with same-account streams, bounded I/O, explicit deadlines and cancellation. Remove the legacy aliases and split handles.
- Enforce a shared version for the bindings, examples and development tools. Validate native package contents without publishing.
- Use the taunicorn package with the taunicorn::bindings module for both blocking and asynchronous operations.
- Add Intel macOS and ARM64 Windows as qualification targets and verify architecture-specific loaders.

This source candidate is not a published release.
