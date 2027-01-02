# SPDX-License-Identifier: MIT OR Apache-2.0
"""Read-only on the checkout. Covector consumes disposable copies only."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]
CRATES = ('rust', 'python', 'javascript')
PACKAGES = ('rust', 'python', 'taunicorn')
LOGS = ('crates/rust/CHANGELOG.md', 'crates/python/CHANGELOG.md', 'CHANGELOG.md')
TOOLS = ('examples/rust', 'benchmark/rust')
TEST_PACKAGE = 'tests/javascript/package.json'
BUMPS = ('major', 'minor', 'patch')
YARN = '.yarn/releases/yarn-4.18.1.cjs'
YARN_SHA = 'a28ad591febb769f939c11f82f89bacad0b0fac0c884d3b78fa2aaaee970907e'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def toml(path):
    return tomllib.loads(path.read_text(encoding='utf-8'))


def data(path):
    def unique(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), 'duplicate JSON key')
        return value

    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)


def versions(root):
    npm = data(root / 'package.json')
    py = toml(root / 'pyproject.toml')
    require(npm['name'] == py['project']['name'] == 'taunicorn', 'wrong package name')
    require(npm.get('publishConfig') == {'registry': 'https://registry.npmjs.org/', 'access': 'public'},
            'npm publication target')
    require('version' in py['project']['dynamic'] and 'version' not in py['project']
            and py['tool']['maturin']['manifest-path'] == 'crates/python/Cargo.toml', 'Python version source')
    version = npm['version']
    result = []
    for key in CRATES:
        manifest = toml(root / 'crates' / key / 'Cargo.toml')
        # Directory and Covector keys are not registry names.
        expected = 'taunicorn' if key == 'rust' else key
        require(manifest['package']['name'] == expected, 'wrong crate ' + key)
        if key == 'rust':
            require(manifest.get('lib', {}).get('name', expected) == expected, 'wrong Rust import')
        else:
            require(manifest['dependencies'].get('taunicorn') == {'path': '../rust', 'version': '=' + version},
                    'Rust core dependency changed: ' + key)
        result.append(manifest['package']['version'])
    for folder in TOOLS:
        tool = toml(root / folder / 'Cargo.toml')
        require(tool['package']['version'] == version and not tool['package']['publish'], 'tool version drift')
        require(tool['dependencies']['taunicorn'] == {'path': '../../crates/rust', 'version': '=' + version},
                'Rust core dependency changed: ' + folder)
    tests = data(root / TEST_PACKAGE)
    require(tests['version'] == version and tests['private'] is True, 'test package version drift')
    require(result == [version] * len(CRATES), 'unapproved version drift')
    return result + [version]


def propose(values, bumps):
    require(len(values) == 4 and bumps and set(bumps) <= set(BUMPS), 'no valid release changes')
    require(len(set(values)) == 1, 'unapproved version drift')
    require(re.fullmatch(r'(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}', values[0]), 'stable SemVer required')
    numbers = list(map(int, values[0].split('.')))
    i = min(BUMPS.index(bump) for bump in bumps)
    numbers[i] += 1
    numbers[i + 1:] = [0] * (2 - i)
    return BUMPS[i], '.'.join(map(str, numbers))


def parse(text):
    match = re.fullmatch(r'---\n(.+?)\n---\n(.+)', text.replace('\r\n', '\n'), re.DOTALL)
    require(match and match[2].strip(), 'missing change header or summary')
    releases = {}
    for line in match[1].splitlines():
        row = re.fullmatch(r'(rust|python|taunicorn): (patch|minor|major)', line)
        require(row and row[1] not in releases, 'invalid or duplicate package/bump')
        releases[row[1]] = row[2]
    summary = match[2].strip()
    require(not re.search(r'\n\s*\n|(?m:^[ \t]*(?:#|[-*+]\s))', summary), 'single paragraph required')
    return releases, summary


def inputs(root):
    folder = root / '.changes'
    require(not folder.is_symlink() and folder.is_dir(), 'invalid change folder')
    cfg = data(folder / 'config.json')
    # Never run arbitrary package hooks from change metadata.
    packages = {}
    for key in PACKAGES:
        js = key == 'taunicorn'
        packages[key] = {'manager': 'javascript' if js else 'rust',
                         'path': '.' if js else './crates/' + key,
                         'packageFileName': 'package.json' if js else 'Cargo.toml', 'releaseTag': False}
        if key != 'rust':
            packages[key]['dependencies'] = ['rust']
    managers = {k: {'version': True, 'publish': False} for k in ('rust', 'javascript')}
    require(cfg == {'packages': packages, 'pkgManagers': managers}, 'unapproved Covector configuration')
    changes = {}
    for path in sorted(folder.iterdir()):
        require(not path.is_symlink(), 'symlink in .changes')
        if path.name in ('config.json', 'README.md', 'blockers.json', 'archive'):
            continue
        require(path.is_file() and re.fullmatch('[a-z0-9][a-z0-9-]{0,62}\\.md', path.name)
                and path.name not in ('readme.md', 'lockstep.md'), 'invalid change path')
        require(0 < path.stat().st_size <= 65536, 'change size')
        changes[path] = parse(path.read_text(encoding='utf-8'))
    return changes


def run(cwd, *args):
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(cwd.parent))
    subprocess.run(args, cwd=cwd, check=True, env=env, timeout=180)


def covector(tree, *args):
    package = ROOT / 'node_modules/covector'
    require(data(package / 'package.json')['version'] == '0.13.2', 'install locked Covector')
    run(tree, 'node', str(package / 'bin/covector.mjs'), *args)


def plan(root):
    values = versions(root)
    changes = inputs(root)
    kind, target = propose(values, [v for entries, _ in changes.values() for v in entries.values()])
    return {'from': dict(zip((*CRATES, 'taunicorn'), values)), 'target': target, 'bump': kind,
            'changes': {p.name: sha(p) for p in changes}}, changes


def copy_inputs(root, tree):
    for name in ('Cargo.toml', 'Cargo.lock', 'rust-toolchain.toml', 'pyproject.toml', 'uv.lock',
                 'package.json', 'yarn.lock', '.yarnrc.yml', YARN, 'README.md', 'CHANGELOG.md',
                 '.changes/config.json', '.changes/blockers.json', '.cargo/config.toml',
                 'crates', 'LICENSE', 'bindings', TEST_PACKAGE, *TOOLS, 'tests/packages.py',
                 'scripts/build_dist.py', 'scripts/artifacts.py', 'scripts/wheel_paths.py', 'scripts/release.py'):
        item = root / name
        require(not item.is_symlink(), 'symlink in release inputs')
        dest = tree / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if item.is_dir():
            def excluded(directory, names):
                skip = set(shutil.ignore_patterns('target', '.git', '.env*', '__pycache__', '*.node',
                                                  '*.pyd', '*.so', 'node_modules')(directory, names))
                require(not any((Path(directory) / n).is_symlink() for n in set(names) - skip), 'symlink')
                return skip
            shutil.copytree(item, dest, ignore=excluded)
        else:
            shutil.copyfile(item, dest)


def set_crate(tree, key, version):
    path = tree / (key if key in TOOLS else 'crates/' + key) / 'Cargo.toml'
    expected = toml(path)
    expected['package']['version'] = version
    parts = re.split(r'(?m)(?=^\[)', path.read_text('utf-8'))
    for i, section in enumerate(parts):
        if section.startswith('[package]\n'):
            parts[i] = re.sub(r'(?m)^version = "[0-9.]+"$', f'version = "{version}"', section)
    content = ''.join(parts)
    if key != 'rust':
        expected['dependencies']['taunicorn']['version'] = '=' + version
        content = re.sub(r'(?m)^(taunicorn = .*?version = "=)[0-9.]+"',
                         lambda m: m[1] + version + '"', content)
    require(tomllib.loads(content) == expected, 'ambiguous crate version')
    path.write_text(content, encoding='utf-8', newline='\n')


def check_sections(tree, target, changes):
    for key, name in zip(PACKAGES, LOGS):
        text = (tree / name).read_text('utf-8')
        marker = f'## [{target}]'
        require(text.count(marker) == 1, 'changelog drift: ' + key)
        section = text.partition(marker)[2].split('\n## ', 1)[0]
        if key != 'rust':
            upgrades = re.findall(r'(?m)^- Upgraded to `rust@([^`]+)`$', section)
            require(upgrades == [target], 'dependency mismatch: ' + key)
        bullets = re.split(r'(?m)^- ', section.partition('\n### Dependencies')[0])[1:]
        for path, (mapped, summary) in changes.items():
            if key not in mapped:
                continue
            expected = ' '.join(summary.split())
            for i, bullet in enumerate(bullets):
                content = ' '.join(bullet.split('\n\n', 1)[0].split())
                if content == expected:
                    del bullets[i]
                    break
            else:
                raise ValueError('missing change: ' + path.name + ' in ' + key)


def check_logs(root, tree, proposal, changes):
    target = proposal['target']
    require(versions(tree) == [target] * 4, 'Covector returned inconsistent versions')
    check_sections(tree, target, changes)
    for key, name in zip(PACKAGES, LOGS):
        text = (tree / name).read_text('utf-8')
        old = (root / name).read_text('utf-8').partition('\n')[2].strip()
        require(text.count(f'## [{target}]') == 1 and old in text, 'changelog mismatch: ' + key)
    for path in changes:
        saved = tree / '.changes/archive' / target / path.name
        require(sha(saved) == proposal['changes'][path.name] == sha(path), 'change archive mismatch')


def prepare(root, tree):
    proposal, changes = plan(root)
    tree.mkdir(parents=True, exist_ok=False)
    copy_inputs(root, tree)
    target = proposal['target']
    archive = tree / '.changes/archive' / target
    require(not (root / '.changes/archive' / target).exists(), 'version already archived')
    archive.mkdir(parents=True)
    for path in changes:
        shutil.copyfile(path, archive / path.name)
        (tree / '.changes' / path.name).write_text(path.read_text('utf-8'), encoding='utf-8', newline='\n')
    # Ensure even a binding-only change bumps the entire public set.
    header = ''.join(f"{key}: {proposal['bump']}\n" for key in PACKAGES)
    note = 'Update all language packages together.'
    sync = tree / '.changes/lockstep.md'
    sync.write_text(f'---\n{header}---\n\n{note}\n', encoding='utf-8', newline='\n')
    shutil.copyfile(sync, archive / sync.name)
    covector(tree, 'version')
    for key in ('python', 'javascript', *TOOLS):
        set_crate(tree, key, target)
    tests = tree / TEST_PACKAGE
    tests.write_text(json.dumps({**data(tests), 'version': target}, indent=2) + '\n',
                     encoding='utf-8', newline='\n')
    check_logs(root, tree, proposal, changes)
    check_sections(tree, target, {sync: parse((archive / sync.name).read_text('utf-8'))})
    require(not inputs(tree), 'unconsumed change')
    for manifest in ('Cargo.toml', *(d + '/Cargo.toml' for d in TOOLS)):
        if (tree / manifest).exists():
            run(tree, 'cargo', 'update', '--workspace', '--manifest-path', manifest)
            run(tree, 'cargo', 'tree', '--locked', '--manifest-path', manifest, '--depth', '0')
    run(tree, 'uv', 'lock')
    run(tree, 'uv', 'lock', '--check')
    require(sha(tree / YARN) == YARN_SHA, 'vendored Yarn mismatch')
    run(tree, 'node', YARN, 'install', '--immutable', '--mode=skip-build')
    for name in ('Cargo.lock', *(d + '/Cargo.lock' for d in TOOLS), 'uv.lock'):
        if not (tree / name).exists():
            continue
        def externals(path):
            return [p for p in toml(path)['package'] if isinstance(p.get('source'), str)
                    or 'registry' in p.get('source', {})]
        require(externals(root / name) == externals(tree / name), 'unexpected dependency drift: ' + name)
    proposal['outputs'] = output_hashes(tree)
    proposal['lockstep'] = sha(archive / 'lockstep.md')
    (archive / 'plan.json').write_text(json.dumps(proposal, indent=2) + '\n', encoding='utf-8')
    print('PREVIEW ONLY:', tree, target)


def output_hashes(root):
    names = [*LOGS, 'package.json', 'Cargo.lock', 'uv.lock', 'yarn.lock', 'pyproject.toml',
             'Cargo.toml', 'rust-toolchain.toml', TEST_PACKAGE,
             *(d + '/' + f for d in TOOLS for f in ('Cargo.toml', 'Cargo.lock')),
             *(f'crates/{name}/Cargo.toml' for name in CRATES)]
    return {name: sha(root / name) for name in names}


def candidate(root):
    values = versions(root)
    require(len(set(values)) == 1 and not inputs(root), 'no synchronized candidate')
    propose(values, ['patch'])
    target = values[0]
    archive = root / '.changes/archive' / target
    require(not archive.is_symlink() and archive.is_dir(), 'missing archive')
    files = list(archive.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in files), 'invalid archive')
    proposal = data(archive / 'plan.json')
    require(proposal['target'] == target and proposal['outputs'] == output_hashes(root), 'output drift')
    require(sha(archive / 'lockstep.md') == proposal['lockstep'], 'lockstep note drift')
    changes = {p.name: sha(p) for p in files if p.name not in ('plan.json', 'lockstep.md')}
    require(changes and changes == proposal['changes'], 'change archive mismatch')
    bumps = []
    notes = {}
    for name in changes:
        require(name.endswith('.md'), 'unexpected archive entry')
        mapped, summary = parse((archive / name).read_text('utf-8'))
        notes[archive / name] = (mapped, summary)
        bumps.extend(mapped.values())
    before = [proposal['from'][k] for k in (*CRATES, 'taunicorn')]
    if proposal.get('migration') is True:
        # Only the historical, heterogeneous first snapshot may skip a lockstep bump.
        require(target == '2.0.0' and proposal['bump'] == 'major' and 'major' in bumps
                and before == ['0.1.0'] * 3 + ['1.0.0'], 'invalid migration history')
    else:
        require(propose(before, bumps) == (proposal['bump'], target), 'unexpected bump')
    sync = archive / 'lockstep.md'
    notes[sync] = parse(sync.read_text('utf-8'))
    require(notes[sync][0] == dict.fromkeys(PACKAGES, proposal['bump']), 'invalid lockstep bump')
    check_sections(root, target, notes)
    print('Archived changes, manifests, locks and changelogs match:', target)


def readiness(root):
    blockers = data(root / '.changes/blockers.json')['P0']
    require(isinstance(blockers, list), 'bad blocker policy')
    errors = list(blockers)
    values = versions(root)
    if len(set(values)) != 1:
        errors.append('versions differ')
    else:
        propose(values, ['patch'])
    if data(root / 'package.json').get('private', True) is not False:
        errors.append('npm private')
    if inputs(root):
        errors.append('pending changes')
    require(not errors, 'BLOCKED: ' + '; '.join(errors))
    candidate(root)
    print('Source preconditions only; no publish authorization.')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=['validate', 'plan', 'prepare', 'readiness', 'verify-yarn', 'candidate'])
    cli.add_argument('--out', type=Path, help='fresh preview directory')
    args = cli.parse_args()
    require(sha(ROOT / YARN) == YARN_SHA, 'vendored Yarn mismatch')
    if args.action == 'verify-yarn':
        print('Yarn 4.18.1: SHA-256 OK')
    elif args.action == 'candidate':
        candidate((args.out or ROOT).resolve())
    elif args.action == 'readiness':
        readiness(ROOT)
    elif args.action in ('validate', 'plan') and not inputs(ROOT):
        candidate(ROOT)
        print('No pending changes; no new version proposed.')
    else:
        proposal, _ = plan(ROOT)
        if args.action == 'validate':
            covector(ROOT, 'status')
        elif args.action == 'prepare':
            dest = args.out or ROOT / 'target' / ('preview-' + uuid.uuid4().hex)
            prepare(ROOT, dest.resolve())
        print(json.dumps(proposal, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc)) from exc