// SPDX-License-Identifier: MIT OR Apache-2.0
import { Connection, Server } from 'taunicorn'

const IO_MS = 5000
const ACCEPT_MS = 30_000
const [mode, role, name] = process.argv.slice(2)

function consume(remaining, part) {
  if (!part.length) throw new Error('unexpected EOF')
  if (!remaining.subarray(0, part.length).equals(part)) throw new Error('unexpected message')
  return remaining.subarray(part.length)
}

function openSync() {
  if (role === 'client') return Connection.connect_sync(name, IO_MS)
  const listener = Server.listen_sync(name, IO_MS)
  try {
    console.log('ready')
    return listener.accept_sync(ACCEPT_MS)
  } finally {
    listener.close()
  }
}

function runSync(expected) {
  const peer = openSync()
  try {
    // Only the standalone CLI may block. Use runAsync for concurrent reads and writes.
    peer.send_sync(Buffer.from(role), IO_MS)
    while (expected.length) {
      const part = peer.receive_sync(Math.min(2, expected.length), IO_MS)
      expected = consume(expected, part)
    }
    if (role === 'client') {
      peer.send_sync(Buffer.from('!'), IO_MS)
      if (peer.receive_sync(1, IO_MS).length) throw new Error('expected EOF')
    }
  } finally {
    peer.close()
  }
}

async function openAsync() {
  if (role === 'client') return Connection.connect(name, IO_MS)
  const listener = await Server.listen(name, IO_MS)
  try {
    console.log('ready')
    return await listener.accept(ACCEPT_MS)
  } finally {
    await listener.close_async()
  }
}

async function receive(peer, expected) {
  while (expected.length) {
    const part = await peer.receive(Math.min(2, expected.length), IO_MS)
    expected = consume(expected, part)
  }
}

async function runAsync(expected) {
  const peer = await openAsync()
  try {
    await Promise.all([receive(peer, expected), peer.send(Buffer.from(role), IO_MS)])
    if (role === 'client') {
      await peer.send(Buffer.from('!'), IO_MS)
      if ((await peer.receive(1, IO_MS)).length) throw new Error('expected EOF')
    }
  } finally {
    await peer.close_async()
  }
}

try {
  if (process.argv.length !== 5 || !['server', 'client'].includes(role) || !['sync', 'async'].includes(mode)) {
    throw new Error('usage: duplex.mjs sync|async server|client NAME')
  }
  // The server also waits for the client's acknowledgement before closing.
  const expected = Buffer.from(role === 'server' ? 'client!' : 'server')
  if (mode === 'sync') runSync(expected)
  else await runAsync(expected)
  console.log('received', role === 'server' ? 'client' : 'server')
} catch (error) {
  const message = error instanceof Error ? error.message : String(error)
  console.error(`${role}: ${message === 'TIMEOUT' ? 'TIMEOUT (deadline exceeded; not retrying)' : message}`)
  process.exitCode = 1
}
