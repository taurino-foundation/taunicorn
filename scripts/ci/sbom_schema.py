"""Validate the detached SBOM formats against checksum-pinned official schemas."""

import hashlib
import json
from urllib.request import urlopen

SCHEMAS = {
    "spdx-v2.3.schema.json": (
        "https://raw.githubusercontent.com/spdx/spdx-spec/aadf3b0b8dbbabdb4d880b0fc714255fea436ff7/schemas/spdx-schema.json",
        "239208b7ac287b3cf5d9a9af23f9d69863971102a5e1587a27a398b43490b89b",
    ),
    "bom-1.5.schema.json": (
        "https://raw.githubusercontent.com/CycloneDX/specification/5fee6af48d43c751dc6a5b31138f06af2b10bac5/schema/bom-1.5.schema.json",
        "2d956c1d05c092695457a91f3b5c57c749793c013ec224a0935807cfc8ae4480",
    ),
    "spdx.schema.json": (
        "https://raw.githubusercontent.com/CycloneDX/specification/5fee6af48d43c751dc6a5b31138f06af2b10bac5/schema/spdx.schema.json",
        "4b345e2329f209f34e960ae2a8e7cb46a166907e6a45e94978565925dc47b359",
    ),
    "jsf-0.82.schema.json": (
        "https://raw.githubusercontent.com/CycloneDX/specification/5fee6af48d43c751dc6a5b31138f06af2b10bac5/schema/jsf-0.82.schema.json",
        "8bae002c25e723db7ee1f26afde680ae1a2b1a8f6b4b4b0fd65dc3becb090aae",
    ),
}


def validators(directory=None):
    from jsonschema import Draft7Validator, FormatChecker
    from referencing import Registry, Resource

    schemas = {}
    for name, (url, expected) in SCHEMAS.items():
        if directory is None:
            with urlopen(url, timeout=30) as response:
                data = response.read(1_000_001)
        else:
            data = (directory / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Official schema checksum mismatch: {name}")
        schemas[name] = json.loads(data)
    registry = Registry().with_resources(
        (s["$id"], Resource.from_contents(s)) for s in schemas.values()
    )
    for name in ("bom-1.5.schema.json", "spdx-v2.3.schema.json"):
        schema = schemas[name]
        Draft7Validator.check_schema(schema)
        yield Draft7Validator(schema, registry=registry, format_checker=FormatChecker())


def validate(validator, data):
    if error := next(validator.iter_errors(data), None):
        raise ValueError(
            f"SBOM schema error at {error.json_path}: {error.message[:250]}"
        )
