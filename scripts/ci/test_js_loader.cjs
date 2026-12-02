const assert = require('node:assert/strict')
const { spawnSync } = require('node:child_process')
const test = require('node:test')
const loader = require.resolve('../../javascript/taunicorn/index.cjs')

function checkLoader(script) {
  const result = spawnSync(
    process.execPath,
    [
      '-e',
      `
        const assert = require('node:assert/strict');
        const load = () => require(${JSON.stringify(loader)});
        delete process.env.NAPI_RS_NATIVE_LIBRARY_PATH;
        delete process.env.NAPI_RS_FORCE_WASI;
        delete process.env.NAPI_RS_WASI_FLAVOR;
        ${script}
      `,
    ],
    { encoding: 'utf8', timeout: 5000 },
  )
  assert.equal(result.status, 0, result.stderr || String(result.error))
}

for (const [platform, arch, glibc] of [
  ['freebsd', 'x64', false],
  ['win32', 'arm64', false],
  ['linux', 'arm64', true],
  ['linux', 'x64', false],
]) {
  test(`rejects ${platform}/${arch} (${glibc ? 'glibc' : 'no glibc'}) before loading a file`, () => {
    checkLoader(`
        Object.defineProperty(process, 'platform', { value: ${JSON.stringify(platform)} });
        Object.defineProperty(process, 'arch', { value: ${JSON.stringify(arch)} });
        process.report.getReport = () => ({ header: ${glibc ? "{ glibcVersionRuntime: '2.28' }" : '{}'} });
        assert.throws(load, {
          code: 'ERR_TAUNICORN_UNSUPPORTED_PLATFORM',
          message: /Bundled targets: Linux x64 \\(glibc\\), Windows x64, macOS x64 and arm64/,
        });
    `)
  })
}

for (const [variable, value] of [
  ['NAPI_RS_FORCE_WASI', 'error'],
  ['NAPI_RS_WASI_FLAVOR', 'wasm32-wasi'],
]) {
  test(`${variable} cannot silently fall back to the native override`, () => {
    checkLoader(`
        process.env.NAPI_RS_NATIVE_LIBRARY_PATH = 'node:assert/strict';
        process.env[${JSON.stringify(variable)}] = ${JSON.stringify(value)};
        assert.throws(load, /WASI binding not found/);
    `)
  })
}
