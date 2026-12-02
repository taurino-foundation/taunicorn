import assert from 'node:assert/strict'
import { realpathSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join, resolve } from 'node:path'
import { Client, Server } from 'taunicorn'

const require = createRequire(import.meta.url)
const [abi] = process.argv.slice(2)
const meta = require('taunicorn/package.json')
assert.equal(meta.name, 'taunicorn')
assert.equal(meta.optionalDependencies, undefined)
const entry = require.resolve('taunicorn')
assert.equal(entry, realpathSync(resolve('node_modules/taunicorn', meta.main)))
const native = Object.keys(require.cache).filter((path) => path.endsWith('.node'))
assert.deepEqual(native, [join(dirname(entry), `taunicorn.${abi}.node`)])
const commonjs = require('taunicorn')
assert.equal(commonjs.Server, Server)
assert.equal(commonjs.Client, Client)
assert.equal(commonjs.__napiBindingTarget, 'native')

const endpoint = `taunicorn-stage-${process.pid}-${Date.now()}`
const server = await Server.listen(endpoint)
async function echo() {
  const stream = await server.acceptTimeout(15000)
  try {
    assert.deepEqual(await stream.receive(1), Buffer.from([255]))
    await stream.send(Buffer.from([0]))
  } finally {
    await stream.close()
  }
}
async function client() {
  const stream = await Client.connect(endpoint)
  try {
    await stream.send(Buffer.from([255]))
    assert.deepEqual(await stream.receive(1), Buffer.from([0]))
  } finally {
    await stream.close()
  }
}
try {
  await Promise.all([echo(), client()])
  console.log(`${meta.name}@${meta.version} (${abi}): bundled CJS, ESM and Node/Node IPC passed`)
} finally {
  await server.stop()
}
