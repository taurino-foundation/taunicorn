# Taunicorn 2.0.0 · acceptance status

| Scope | Status | Evidence |
| --- | --- | --- |
| Baseline | GREEN | `44d1770` restored from the verified follow-up bundle; upstream `main` at `c78ae3f`. |
| Native qualification | YELLOW | [Historical scope](HANDOVER.md); the acceptance branch requires new builds. |
| Public npm release | BLOCKED | Previous E401 resolved: `npm whoami` and `npm org ls taurino-foundation` succeeded (owner). The required npm name is `taunicorn` without a scope. Authenticated and anonymous lookups returned 404; this does not establish name availability. Local host-only test packages must not ship. [Release gates](.changes/blockers.json) remain in force. |
