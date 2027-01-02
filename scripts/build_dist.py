# SPDX-License-Identifier: MIT OR Apache-2.0
"""Build local test archives from a clean checkout. Never publish or sign."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YARN = '.yarn/releases/yarn-4.18.1.cjs'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='new build directory, e.g. target/check')
    args = parser.parse_args()
    out = args.out.resolve()
    dist, raw, target = out / 'dist', out / 'raw', out / 'cargo'
    if any((ROOT / 'bindings/javascript').glob('*.node')):
        raise SystemExit('Use a clean checkout: existing native module')
    if any(os.environ.get(k) for k in ('RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS', 'RUSTC_WRAPPER',
                                       'RUSTC_WORKSPACE_WRAPPER')):
        raise SystemExit('Unexpected compiler override')
    out.mkdir(parents=True, exist_ok=False)
    dist.mkdir()
    # Cargo environment rustflags replace target configuration. Retain the MSVC static CRT.
    flags = ['-C', 'target-feature=+crt-static'] if sys.platform == 'win32' else []
    roots = [(Path.home(), 'user'), (Path(tempfile.gettempdir()), 'temp'),
             (Path(os.environ.get('CARGO_HOME', Path.home() / '.cargo')), 'cargo'),
             (ROOT, 'source'), (out, 'output')]
    for path, label in roots:
        for prefix in dict.fromkeys((str(path.resolve()), path.resolve().as_posix())):
            flags.append(f'--remap-path-prefix={prefix}=/_tu/{label}')
    env = dict(os.environ, CARGO_TARGET_DIR=str(target), CARGO_ENCODED_RUSTFLAGS='\x1f'.join(flags),
               HUSKY='0', YARN_ENABLE_SCRIPTS='false')

    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=ROOT, env=env, timeout=1200)

    run(sys.executable, '-I', 'scripts/release.py', 'verify-yarn')
    run('node', YARN, 'install', '--immutable', '--mode=skip-build')
    run('uv', 'lock', '--check')
    run('cargo', 'package', '--locked', '-p', 'taunicorn')
    run('node', YARN, 'build')
    npm = shutil.which('npm')
    if not npm:
        raise SystemExit('npm required')
    run(npm, 'pack', '--dry-run', '--ignore-scripts')
    run(npm, 'pack', '--ignore-scripts', '--pack-destination', str(dist))
    run('uv', 'build', '--out-dir', str(raw))
    wheel, = raw.glob('*.whl')
    source, = raw.glob('*.tar.gz')
    crate, = (target / 'package').glob('*.crate')
    shutil.copyfile(source, dist / source.name)
    shutil.copyfile(crate, dist / crate.name)
    run(sys.executable, '-I', 'scripts/wheel_paths.py', str(wheel), str(dist))
    run(sys.executable, '-I', 'scripts/artifacts.py', str(dist), '--report', str(out / 'inventory.json'))
    run(sys.executable, '-I', 'tests/packages.py', str(dist))


if __name__ == '__main__':
    main()
