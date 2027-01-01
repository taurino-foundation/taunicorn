// SPDX-License-Identifier: MIT OR Apache-2.0
import { Connection, Server } from 'taunicorn'

const [language, mode, role, name, ...params] = process.argv.slice(2)
const [size, warmup, count] = params.map(Number)
const asynchronous = mode === 'async'
const server = role === 'server'
const ms = 5000
const now = process.hrtime.bigint
const controls = process.stdin[Symbol.asyncIterator]()

async function gate(label) {
  console.log(label, process.pid)
  const { value } = await controls.next()
  if (value?.toString() !== '!') throw new Error('benchmark controller disconnected')
}

// The two entry paths call the same Node binding, not different transports.
const ops =
  language === 'typescript'
    ? (await import('../../target/bench-ts/operations.js')).operations(asynchronous, ms)
    : {
        listen: (name) => (asynchronous ? Server.listen(name, ms) : Server.listen_sync(name, ms)),
        connect: (name) => (asynchronous ? Connection.connect(name, ms) : Connection.connect_sync(name, ms)),
        accept: (server) => (asynchronous ? server.accept(ms) : server.accept_sync(ms)),
        send: (peer, data) => (asynchronous ? peer.send(data, ms) : peer.send_sync(data, ms)),
        receive: (peer, size) => (asynchronous ? peer.receive(size, ms) : peer.receive_sync(size, ms)),
        close: (handle) => (asynchronous ? handle.close_async() : handle.close()),
      }

const result = server ? {} : { send: [], receive: [], round_trip: [] }
const data = Buffer.alloc(size)
for (let i = 0; i < size; i++) data[i] = i & 255
let listener
try {
  if (server) {
    const start = now()
    listener = ops.listen(name)
    if (asynchronous) listener = await listener
    result.listen = [Number(now() - start)]
  }
  await gate('ready')
  const open = now()
  let peer = server ? ops.accept(listener) : ops.connect(name)
  if (asynchronous) peer = await peer
  result[server ? 'accept' : 'connect'] = [Number(now() - open)]
  try {
    let batch
    for (let i = 0; i < warmup + count; i++) {
      if (i === warmup) batch = now()
      data.writeUInt32LE(i)
      let start, sent
      if (!server) {
        start = now()
        const sending = ops.send(peer, data)
        if (asynchronous) await sending
        sent = now()
      }
      const chunks = []
      for (let left = size; left > 0;) {
        let chunk = ops.receive(peer, Math.min(65536, left))
        if (asynchronous) chunk = await chunk
        if (!chunk.length) throw new Error('unexpected EOF')
        chunks.push(chunk)
        left -= chunk.length
      }
      const frame = chunks.length === 1 ? chunks[0] : Buffer.concat(chunks)
      const end = now()
      if (!frame.equals(data)) throw new Error(`corrupt frame ${i}`)
      if (server) {
        const echo = ops.send(peer, frame)
        if (asynchronous) await echo
      } else if (i >= warmup) {
        result.send.push(Number(sent - start))
        result.receive.push(Number(end - sent))
        result.round_trip.push(Number(end - start))
      }
    }
    if (!server) result.elapsed_ns = Number(now() - batch)
    await gate('exchanged')
  } finally {
    const start = now()
    const closing = ops.close(peer)
    if (asynchronous) await closing
    result[server ? 'close_peer' : 'close_client'] = [Number(now() - start)]
  }
} finally {
  process.stdin.destroy()
  if (listener) {
    const start = now()
    const closing = ops.close(listener)
    if (asynchronous) await closing
    result.close_server = [Number(now() - start)]
  }
}
console.log(JSON.stringify(result))