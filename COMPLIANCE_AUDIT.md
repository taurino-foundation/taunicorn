# Distribution review checklist

This is an engineering checklist, not a declaration of legal compliance. `MIT OR Apache-2.0` denotes a choice for eligible project code. Preserve third-party grants, notices and modification history separately. Do not infer the ownership of a dependency from the root license.

For each candidate compare `LICENSE/` with the texts shipped in the Rust archive, sdist, wheel and npm tarball. Review vendored Yarn, generated scaffolding, linker inputs and every redistributable native component. Compare the dependency inventory with the actual linked and shipped files. Record source, version, checksum, license options, copyright attribution and any required NOTICE text. Resolve unknown rights before distribution. The local inventory is not a signed release SBOM.

See [generator provenance](docs/GENERATORS.md), [archive verification](docs/ARTIFACTS.md) and [release policy](RELEASING.md).
