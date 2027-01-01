// SPDX-License-Identifier: MIT OR Apache-2.0
import ipc = require('taunicorn')
import { ACCEPT_MS, IO_MS, consume, expected, name, report, role } from './protocol.cjs'

function openSync(): ipc.Connection {
  if (role === 'client') return ipc.Connection.connect_sync(name, IO_MS)
  const listener = ipc.Server.listen_sync(name, IO_MS)
  try {
    console.log('ready')
    return listener.accept_sync(ACCEPT_MS)
  } finally {
    listener.close()
  }
}

function runSync(remaining: Buffer): void {
  const peer = openSync()
  try {
    // Only the standalone CLI may block. See async.mts for concurrent reads and writes.
    peer.send_sync(Buffer.from(role), IO_MS)
    while (remaining.length) {
      const part = peer.receive_sync(Math.min(2, remaining.length), IO_MS)
      remaining = consume(remaining, part)
    }
    if (role === 'client') {
      peer.send_sync(Buffer.from('!'), IO_MS)
      if (peer.receive_sync(1, IO_MS).length) throw new Error('expected EOF')
    }
  } finally {
    peer.close()
  }
}

try {
  runSync(expected)
  console.log('received', role === 'server' ? 'client' : 'server')
} catch (error) {
  report(error)
}
