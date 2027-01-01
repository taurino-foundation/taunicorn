// SPDX-License-Identifier: MIT OR Apache-2.0
import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import { performance } from 'node:perf_hooks'
import { Connection, Server } from 'taunicorn'

const endpoint = `bench-${randomUUID()}`
const server = Server.listen_sync(endpoint, 5000)
try {
  const client = Connection.connect_sync(endpoint, 5000)
  const peer = server.accept_sync(5000)
  try {
    const data = Buffer.from([42])
    const samples = []
    for (let i = -100; i < 1000; i++) {
      const start = performance.now()
      client.send_sync(data, 5000)
      peer.send_sync(peer.receive_sync(1, 5000), 5000)
      const reply = client.receive_sync(1, 5000)
      const us = (performance.now() - start) * 1000
      assert.deepEqual(reply, data)
      if (i >= 0) samples.push(us)
    }
    samples.sort((a, b) => a - b)
    console.log('Same process, 1-byte sync round trip (µs)', {
      samples: samples.length,
      median: (samples[499] + samples[500]) / 2,
      p95: samples[949],
      p99: samples[989],
    })
  } finally {
    client.close()
    peer.close()
  }
} finally {
  server.close()
}
