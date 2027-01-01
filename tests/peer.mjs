// SPDX-License-Identifier: MIT OR Apache-2.0
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import ipc, { Server, Connection } from 'taunicorn'

assert.equal(ipc, createRequire(import.meta.url)('taunicorn'))
assert.equal(ipc.Server, Server)
assert.equal(ipc.Connection, Connection)
const server = await Server.listen(process.argv[2], 5000)
try {
  console.log('ready')
  const peer = await server.accept(10000)
  try {
    assert.deepEqual(await peer.receive(1, 5000), Buffer.from([255]))
    await peer.send(Buffer.from([0]), 5000)
    assert.deepEqual(await peer.receive(1, 5000), Buffer.from([1]))
  } finally {
    await peer.close_async()
  }
} finally {
  server.close()
}
