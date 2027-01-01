# SPDX-License-Identifier: MIT OR Apache-2.0
"""Normalize Maturin workspace identities in an unsigned wheel before signing/testing."""
import argparse
import base64
import csv
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from urllib.parse import unquote


def normalize(item):
    if isinstance(item, list):
        return [normalize(v) for v in item]
    if isinstance(item, dict):
        return {key: normalize(value) for key, value in item.items()}
    if not isinstance(item, str):
        return item
    match = re.fullmatch(r'path\+file:///[^#]+/crates/(python#|rust#(?:taunicorn@)?)([0-9.]+(?: bin-target-[0-9]+)?)', item)
    if match:
        return 'workspace:crates/' + match[1] + match[2]
    package = re.fullmatch(r'pkg:cargo/(python|rust|taunicorn)@([0-9.]+)\?download_url=file://([^#]+)(#src/lib.rs)?', item)
    if package:
        name, version, path, source = package.groups()
        folder = 'rust' if name == 'taunicorn' else name
        if path.replace('\\', '/') == {'python': '.', 'rust': '../rust'}[folder]:
            suffix = '/src/lib.rs' if source else ''
            return f'pkg:cargo/{name}@{version}#crates/{folder}{suffix}'
    value = unquote(unquote(item)).replace('\\', '/')
    if re.search(r'(?i)file:|(?:^|/)(?:users|home|tmp|private/var/folders)/|\b[a-z]:/', value):
        raise ValueError('unmapped local identifier in SBOM')
    return item


def record_entry(name, payload):
    digest = base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).rstrip(b'=').decode()
    return [name, 'sha256=' + digest, str(len(payload))]


def check_record(files, record):
    actual = list(csv.reader(io.StringIO(files[record].decode('utf-8'))))
    expected = [record_entry(k, v) for k, v in files.items() if k != record] + [[record, '', '']]
    if sorted(actual) != sorted(expected):
        raise ValueError('wheel RECORD mismatch')


def convert(src, directory):
    with zipfile.ZipFile(src) as whl:
        names = whl.namelist()
        if len(set(names)) != len(names) or any(n.endswith(('.jws', '.p7s')) for n in names):
            raise ValueError('signed or ambiguous wheel')
        files = {name: whl.read(name) for name in names}
        record, = (n for n in names if n.endswith('.dist-info/RECORD'))
        sbom, = (n for n in names if n.endswith('.dist-info/sboms/python.cyclonedx.json'))
        check_record(files, record)
        before = json.loads(files[sbom])
        after = normalize(before)
        if before['bomFormat'] != 'CycloneDX' or not before['components'] or not before['dependencies']:
            raise ValueError('expected complete CycloneDX graph')
        refs = [row['ref'] for row in after['dependencies']]
        if len(refs) != len(set(refs)):
            raise ValueError('non-unique dependency identity')
        files[sbom] = (json.dumps(after, indent=2, ensure_ascii=False) + '\n').encode()
        rows = io.StringIO(newline='')
        writer = csv.writer(rows, lineterminator='\n')
        writer.writerows(record_entry(k, v) for k, v in files.items() if k != record)
        writer.writerow([record, '', ''])
        files[record] = rows.getvalue().encode()
        check_record(files, record)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / src.name
        with zipfile.ZipFile(path, 'x') as out:
            for info in whl.infolist():
                out.writestr(info, files[info.filename])
    with zipfile.ZipFile(path) as out:
        check_record({k: out.read(k) for k in out.namelist()}, record)
    print('unsigned wheel, preserved graph:', len(after['components']), 'components;',
          len(refs), 'dependency records; SHA256 before/after:',
          hashlib.sha256(src.read_bytes()).hexdigest(), hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    convert(args.source, args.directory)
