// SPDX-License-Identifier: MIT OR Apache-2.0
const assert = require('node:assert/strict')
const { api } = require('./contract.json')
const ipc = require('taunicorn')
assert.deepEqual(Object.getOwnPropertyNames(ipc).sort(), Object.keys(api).sort())
for (const [name, methods] of Object.entries(api)) {
  const cls = ipc[name]
  const statics = Object.getOwnPropertyNames(cls).filter((k) => !['length', 'name', 'prototype'].includes(k))
  const instance = Object.getOwnPropertyNames(cls.prototype).filter((k) => k !== 'constructor')
  assert.deepEqual([...statics, ...instance].sort(), Object.keys(methods).sort())
  for (const [method, args] of Object.entries(methods)) {
    const source = /^(listen|connect)(_sync)?$/.test(method) ? cls : cls.prototype
    assert.equal(source[method].length, args.length, `${name}.${method}`)
    const signature = source[method].toString().match(/^[^(]*\(([^)]*)\)/)[1]
    assert.deepEqual(signature ? signature.split(',').map((p) => p.trim()) : [], args)
  }
}
if (process.argv[2]) {
  const c = ipc.Connection.connect_sync(process.argv[2], 5000)
  try {
    c.send_sync(Buffer.from([255]), 5000)
    assert.deepEqual(c.receive_sync(1, 5000), Buffer.from([0]))
    c.send_sync(Buffer.from([1]), 5000)
    assert.deepEqual(c.receive_sync(1, 5000), Buffer.alloc(0))
  } finally {
    c.close()
  }
}
