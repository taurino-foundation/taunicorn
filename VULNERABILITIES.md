# Risk register

These are deployment limitations and open verification tasks, not assigned vulnerability identifiers. Report new suspected defects [privately](SECURITY.md).

| Priority | Risk | Required mitigation |
| --- | --- | --- |
| P0 | A process running as the same user can act as a trusted peer. | Do not deploy when executable authentication or cross-user isolation is required. Review the application trust boundary. |
| P0 | Permission and identity branches vary across operating systems. | Verify each intended host using separate test principals, including denial and cleanup. |
| P0 | Binary provenance and rights may differ across distributions. | Review both licensing routes, dependency notices, registry ownership, signatures and artifact inventories. |
| P1 | Stale Unix socket names can prevent a restart. | Use fresh names and a controlled offline cleanup policy. |
| P1 | Slow consumers can delay cleanup and create backpressure. | Bound pending tasks, size, request rate and total transaction time. |
