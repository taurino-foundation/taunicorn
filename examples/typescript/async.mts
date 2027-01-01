// SPDX-License-Identifier: MIT OR Apache-2.0
import { Connection, Server } from 'taunicorn'
import { ACCEPT_MS, IO_MS, consume, expected, name, report, role } from './protocol.cjs'

async function openAsync(): Promise<Connection> {
  if (role === 'client') return Connection.connect(name, IO_MS)
  const listener = await Server.listen(name, IO_MS)
  try {
    console.log('ready')
    return await listener.accept(ACCEPT_MS)
  } finally {
    await listener.close_async()
  }
}

async function receive(peer: Connection, remaining: Buffer): Promise<void> {
  while (remaining.length) {
    const part = await peer.receive(Math.min(2, remaining.length), IO_MS)
    remaining = consume(remaining, part)
  }
}

try {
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
  console.log('received', role === 'server' ? 'client' : 'server')
} catch (error) {
  report(error)
}
