import { execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { mkdtemp, realpath, rm } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { Worker } from 'node:worker_threads'
import test from 'ava'

const require = createRequire(import.meta.url)
const load = () => import('../../bindings/javascript/index.js')
const endpoint = () => `js-${randomUUID()}`
const timeout = 5000
const invalid = { instanceOf: Error, message: 'INVALID_ARGUMENT' }
const closed = { instanceOf: Error, message: 'CLOSED' }
const names = (value: object) => Object.getOwnPropertyNames(value).sort()

test.serial('ESM and CommonJS expose only the same two classes outside the project cwd', async (t) => {
  const cwd = process.cwd()
  const dir = await mkdtemp(join(tmpdir(), randomUUID()))
  try {
    process.chdir(await realpath(dir))
    const esm = await load()
    const cjs = require('../..')
    t.is(esm.default, cjs)
    t.deepEqual(names(esm), ['Connection', 'Server', 'default'])
    t.deepEqual(names(cjs), ['Connection', 'Server'])
    t.is(cjs.Server, esm.Server)
    t.is(cjs.Connection, esm.Connection)
    const local = dirname(require.resolve('../..'))
    const binaries = Object.keys(require.cache).filter((file) => file.endsWith('.node') && file.includes('taunicorn.'))
    t.deepEqual(binaries.map(dirname), [local])
    t.deepEqual(names(require(binaries[0])), ['Connection', 'Server'])
    for (const [factory, cls] of [
      ['listen', esm.Server],
      ['connect', esm.Connection],
    ] as const) {
      t.deepEqual(names(cls), [factory, `${factory}_sync`, 'length', 'name', 'prototype'].sort())
      t.throws(() => Reflect.construct(cls, []), invalid)
    }
    t.deepEqual(names(esm.Server.prototype), ['accept', 'accept_sync', 'close', 'close_async', 'constructor'])
    t.deepEqual(names(esm.Connection.prototype), [
      'close',
      'close_async',
      'constructor',
      'receive',
      'receive_sync',
      'send',
      'send_sync',
    ])
  } finally {
    process.chdir(cwd)
    await rm(dir, { recursive: true })
  }
})

test('unsupported platforms and musl are refused before any native override is loaded', (t) => {
  const probe = `
    const assert = require('node:assert/strict')
    process.env.NAPI_RS_NATIVE_LIBRARY_PATH = 'node:fs'
    for (const [platform, arch] of [['linux', 'x64'], ['darwin', 'ia32'], ['freebsd', 'arm64'], ['win32', 'ia32']]) {
      Object.defineProperties(process, {
        platform: { value: platform, configurable: true },
        arch: { value: arch, configurable: true },
        report: { value: { getReport: () => ({ header: {}, sharedObjects: ['ld-musl-x86_64.so.1'] }) }, configurable: true },
      })
      assert.throws(() => require(process.argv[1]), /Unsupported platform/)
    }
  `
  t.notThrows(() => execFileSync(process.execPath, ['--input-type=commonjs', '-e', probe, require.resolve('../..')]))
})

test('Intel macOS and ARM64 Windows request only their matching local binary', (t) => {
  const probe = `
    const assert = require('node:assert/strict')
    const fs = require('node:fs')
    const vm = require('node:vm')
    const source = fs.readFileSync(process.argv[1], 'utf8')
    for (const [platform, arch, file] of [['darwin', 'x64', 'darwin-x64'], ['win32', 'arm64', 'win32-arm64-msvc']]) {
      const stop = new Error('module requested')
      const load = (name) => {
        if (name.startsWith('node:')) return require(name)
        assert.equal(name, './taunicorn.' + file + '.node')
        throw stop
      }
      assert.throws(() => vm.runInNewContext(source, {
        process: { platform, arch, config: { variables: {} } }, require: load,
      }), (err) => err === stop)
    }
  `
  t.notThrows(() => execFileSync(process.execPath, ['--input-type=commonjs', '-e', probe, require.resolve('../..')]))
})

test('sync: accepted streams survive server close; EOF is an empty Buffer', async (t) => {
  const { Server, Connection } = await load()
  const name = endpoint()
  const server = Server.listen_sync(name, 2147483647)
  t.teardown(() => server.close())
  t.throws(() => server.accept_sync(10), { message: 'TIMEOUT' })
  const client = Connection.connect_sync(name, timeout)
  t.teardown(() => client.close())
  const peer = server.accept_sync(timeout)
  t.teardown(() => peer.close())
  t.true(peer instanceof Connection)
  t.is(server.close(), undefined)
  t.throws(() => server.accept_sync(timeout), closed)
  t.is(client.send_sync(Buffer.from([0, 255]), timeout), undefined)
  t.deepEqual(peer.receive_sync(1, timeout), Buffer.from([0]))
  t.deepEqual(peer.receive_sync(65536, timeout), Buffer.from([255]))
  t.is(peer.close(), undefined)
  const eof = client.receive_sync(1, timeout)
  t.true(Buffer.isBuffer(eof))
  t.is(eof.length, 0)
  t.throws(() => peer.send_sync(Buffer.alloc(0), timeout), closed)
  t.throws(() => server.accept_sync(0), invalid)
  t.throws(() => peer.send_sync(Buffer.alloc(0), 0), invalid)
  t.throws(() => peer.receive_sync(1, 0), invalid)
})

test.serial('async snapshots have a finite budget and release it on close', async (t) => {
  const { Server, Connection } = await load()
  const name = endpoint()
  const server = await Server.listen(name, timeout)
  t.teardown(() => server.close())
  const [peer, client] = await Promise.all([server.accept(timeout), Connection.connect(name, timeout)])
  t.teardown(() => peer.close())
  t.teardown(() => client.close())
  const payload = Buffer.alloc(16 * 1024 * 1024)
  const blocked = Promise.allSettled(Array.from({ length: 4 }, () => client.send(payload, timeout)))
  try {
    await t.throwsAsync(client.send(payload, 200), { message: 'LIMIT' })
  } finally {
    client.close()
    await blocked
  }
  const [reader, writer] = await Promise.all([server.accept(timeout), Connection.connect(name, timeout)])
  t.teardown(() => reader.close())
  t.teardown(() => writer.close())
  await writer.send(Buffer.from([42]), timeout)
  t.deepEqual(await reader.receive(1, timeout), Buffer.from([42]))
})

test('async: bidirectional bytes, immediate input snapshot and cancellation', async (t) => {
  const { Server, Connection } = await load()
  const name = endpoint()
  const server = await Server.listen(name, timeout)
  t.teardown(() => server.close())
  await t.throwsAsync(server.accept(10), { message: 'TIMEOUT' })
  const [peer, client] = await Promise.all([server.accept(timeout), Connection.connect(name, timeout)])
  t.teardown(() => client.close())
  t.teardown(() => peer.close())
  await t.throwsAsync(peer.receive(1, 10), { message: 'TIMEOUT' })
  const input = Buffer.from([42])
  const sent = client.send(input, timeout)
  input.fill(0)
  const [a, b] = await Promise.all([
    peer.receive(1, timeout),
    client.receive(1, timeout),
    peer.send(input, timeout),
    sent,
  ])
  t.deepEqual(a, Buffer.from([42]))
  t.deepEqual(b, Buffer.from([0]))
  const shared = Buffer.from(new SharedArrayBuffer(1))
  shared[0] = 123
  await peer.send(shared, timeout)
  t.deepEqual(client.receive_sync(1, timeout), Buffer.from([123]))
  const accepting = t.throwsAsync(server.accept(timeout), closed)
  const reading = t.throwsAsync(peer.receive(1, timeout), closed)
  await Promise.all([server.close_async(), peer.close_async(), accepting, reading])
  await t.throwsAsync(peer.send(Buffer.alloc(0), timeout), closed)
  t.deepEqual(await client.receive(1, timeout), Buffer.alloc(0))
})

test('both APIs reject missing, out-of-range and coerced arguments before native conversion', async (t) => {
  const { Server, Connection } = await load()
  for (const value of ['', null, 1, '../bad']) {
    t.throws(() => Server.listen_sync(value as string, timeout), invalid)
    await t.throwsAsync(Connection.connect(value as string, timeout), invalid)
  }
  const name = endpoint()
  const server = Server.listen_sync(name, timeout)
  t.teardown(() => server.close())
  const client = await Connection.connect(name, timeout)
  t.teardown(() => client.close())
  const peer = server.accept_sync(timeout)
  t.teardown(() => peer.close())
  const data = Buffer.alloc(0)
  for (const value of [undefined, null, false, '1', 1n, 0, -1, 1.1, NaN, Infinity, 2147483648, 4294967297]) {
    const ms = value as number
    await t.throwsAsync(Server.listen(endpoint(), ms), invalid)
    t.throws(() => Connection.connect_sync(name, ms), invalid)
    await t.throwsAsync(server.accept(ms), invalid)
    t.throws(() => server.accept_sync(ms), invalid)
    await t.throwsAsync(client.send(data, ms), invalid)
    t.throws(() => client.send_sync(data, ms), invalid)
    await t.throwsAsync(peer.receive(1, ms), invalid)
    t.throws(() => peer.receive_sync(1, ms), invalid)
  }
  for (const n of [0, -1, 65537, 1.1, 4294967297, '1', undefined]) {
    await t.throwsAsync(peer.receive(n as number, 20), invalid)
    t.throws(() => peer.receive_sync(n as number, 20), invalid)
  }
  for (const value of [
    null,
    'a',
    new Uint8Array(1),
    Object.create(Buffer.prototype),
    Buffer.alloc(16 * 1024 * 1024 + 1),
  ]) {
    await t.throwsAsync(client.send(value, 20), invalid)
    t.throws(() => client.send_sync(value, 20), invalid)
  }
})

test.serial('a worker can block on IPC without blocking the main event loop', async (t) => {
  const { Server } = await load()
  const name = endpoint()
  const listener = await Server.listen(name, timeout)
  t.teardown(() => listener.close())
  const worker = new Worker(
    `const { workerData } = require('node:worker_threads')
     const { Connection } = require(workerData.entry)
     const peer = Connection.connect_sync(workerData.name, 5000)
     try {
       peer.send_sync(Buffer.from([42]), 5000)
       require('node:assert/strict').deepEqual(peer.receive_sync(1, 5000), Buffer.from([43]))
     } finally { peer.close() }`,
    { eval: true, execArgv: [], workerData: { name, entry: require.resolve('../..') } },
  )
  const exited = new Promise<number | Error>((resolve) => {
    worker.once('error', (err) => resolve(err instanceof Error ? err : new Error(String(err))))
    worker.once('exit', resolve)
  })
  t.teardown(async () => {
    await worker.terminate()
  })
  const peer = await listener.accept(timeout)
  t.teardown(() => peer.close())
  t.deepEqual(await peer.receive(1, timeout), Buffer.from([42]))
  await peer.send(Buffer.from([43]), timeout)
  t.is(await exited, 0)
})
