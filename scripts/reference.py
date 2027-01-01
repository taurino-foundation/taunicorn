# SPDX-License-Identifier: MIT OR Apache-2.0
"""Generate binding references from installed Python classes and documented Node declarations."""
import argparse
import inspect
import json
import pydoc
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def node_docs(api, text):
    sections = ['# Taunicorn — JavaScript and TypeScript']
    blocks = re.findall(r'export declare class (\w+) \{(.*?)\n\}', text, re.DOTALL)
    if sorted(name for name, _ in blocks) != sorted(api):
        raise ValueError('class declarations differ from the contract')
    for name, body in blocks:
        sections.append('## ' + name)
        seen = {}
        for doc, signature, method, params in re.findall(
            r'/\*\* ([^*\n]+?) \*/\s+((?:static )?(\w+)\(([^)]*)\): [^\n]+)', body
        ):
            if method in seen or not doc.strip():
                raise ValueError('duplicate or empty documentation: ' + method)
            seen[method] = [p.split(':')[0].strip() for p in params.split(',') if p]
            sections.append(f'`{signature}`\n\n{doc}')
        declared = re.findall(r'(?m)^\s+(?:static )?(\w+)\(', body)
        if seen != api[name] or sorted(declared) != sorted(seen):
            raise ValueError('undocumented or inconsistent method: ' + name)
    return '\n\n'.join(sections) + '\n'


def main():
    import taunicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    out = parser.parse_args().out
    api = json.loads((ROOT / 'tests/contract.json').read_bytes())['api']
    subprocess.run(['node', 'tests/contract.cjs'], cwd=ROOT, timeout=30, check=True)
    node = node_docs(api, (ROOT / 'bindings/javascript/index.d.ts').read_text('utf-8'))
    renderer = pydoc.HTMLDoc()
    body = []
    if set(taunicorn.__all__) != set(api):
        raise ValueError('Python export mismatch')
    for name, methods in api.items():
        cls = getattr(taunicorn, name)
        if {m for m in dir(cls) if not m.startswith('_')} != set(methods):
            raise ValueError('Python method mismatch')
        for method in methods:
            if not inspect.getdoc(getattr(cls, method)):
                raise ValueError(f'undocumented: {name}.{method}')
        body.append(renderer.docclass(cls))
    out.mkdir(parents=True, exist_ok=False)
    (out / 'python.html').write_text(renderer.page('Taunicorn', ''.join(body)), encoding='utf-8')
    (out / 'node.md').write_text(node, encoding='utf-8')
    print('References generated:', sum(map(len, api.values())), 'operations per binding')


if __name__ == '__main__':
    main()