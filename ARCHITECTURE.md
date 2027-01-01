# System overview

[Engineering report: admission, data flow and performance](docs/engineering-report.pdf) · [LaTeX source](docs/engineering-report.tex)

The [architecture guide](docs/ARCHITECTURE.md) traces a call from the language bindings to the local OS transport. Start with the [API contract](docs/API.md), then review [account admission](docs/SECURITY.md), [implementation ownership](docs/IMPLEMENTATION_PLAN.md) and the [benchmark methodology](docs/BENCHMARKS.md). The decision records are maintained as [bindings source](docs/ADR-bindings.tex) ([PDF](docs/ADR-bindings.pdf)) and [release source](docs/ADR-release.tex) ([PDF](docs/ADR-release.pdf)).