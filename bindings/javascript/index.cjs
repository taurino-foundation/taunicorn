'use strict'

const { Buffer } = require('node:buffer')
const { isSharedArrayBuffer, isUint8Array } = require('node:util/types')

function loadNative() {
  const { platform, arch, config } = process
  if (platform === 'darwin' && arch === 'arm64') return require('./taunicorn.darwin-arm64.node')
  if (platform === 'darwin' && arch === 'x64') return require('./taunicorn.darwin-x64.node')
  if (platform === 'freebsd' && arch === 'x64') return require('./taunicorn.freebsd-x64.node')
  if (platform === 'linux' && arch === 'x64' && process.report?.getReport?.().header?.glibcVersionRuntime) {
    return require('./taunicorn.linux-x64-gnu.node')
  }
  if (
    platform === 'win32' &&
    config.variables.shlib_suffix !== 'dll.a' &&
    config.variables.node_target_type !== 'shared_library'
  ) {
    if (arch === 'x64') return require('./taunicorn.win32-x64-msvc.node')
    if (arch === 'arm64') return require('./taunicorn.win32-arm64-msvc.node')
  }
  throw new Error(`Unsupported platform: ${platform}-${arch}`)
}

const native = loadNative()
const token = Symbol()

function check(condition) {
  if (!condition) throw new Error('INVALID_ARGUMENT')
}

function name(endpoint) {
  check(typeof endpoint === 'string' && endpoint.length > 0)
  return endpoint
}

// N-API would silently truncate fractions and wrap large numbers to u32.
function timeout(timeout_ms) {
  check(Number.isInteger(timeout_ms) && timeout_ms >= 1 && timeout_ms <= 2147483647)
  return timeout_ms
}

function size(max_bytes) {
  check(Number.isInteger(max_bytes) && max_bytes >= 1 && max_bytes <= 65536)
  return max_bytes
}

function bytes(data) {
  check(isUint8Array(data) && Buffer.isBuffer(data) && data.byteLength <= 16 * 1024 * 1024)
  // Another thread could write shared memory even during the native call.
  return isSharedArrayBuffer(data.buffer) ? Buffer.from(data) : data
}

class Server {
  #inner

  constructor(key, inner) {
    check(key === token)
    this.#inner = inner
  }

  static async listen(endpoint, timeout_ms) {
    return new Server(token, await native.Server.listen(name(endpoint), timeout(timeout_ms)))
  }

  static listen_sync(endpoint, timeout_ms) {
    return new Server(token, native.Server.listen_sync(name(endpoint), timeout(timeout_ms)))
  }

  async accept(timeout_ms) {
    return new Connection(token, await this.#inner.accept(timeout(timeout_ms)))
  }

  accept_sync(timeout_ms) {
    return new Connection(token, this.#inner.accept_sync(timeout(timeout_ms)))
  }

  close() {
    this.#inner.close()
  }

  close_async() {
    return this.#inner.close_async()
  }
}

class Connection {
  #inner

  constructor(key, inner) {
    check(key === token)
    this.#inner = inner
  }

  static async connect(endpoint, timeout_ms) {
    return new Connection(token, await native.Connection.connect(name(endpoint), timeout(timeout_ms)))
  }

  static connect_sync(endpoint, timeout_ms) {
    return new Connection(token, native.Connection.connect_sync(name(endpoint), timeout(timeout_ms)))
  }

  async send(data, timeout_ms) {
    return this.#inner.send(bytes(data), timeout(timeout_ms))
  }

  send_sync(data, timeout_ms) {
    this.#inner.send_sync(bytes(data), timeout(timeout_ms))
  }

  async receive(max_bytes, timeout_ms) {
    return this.#inner.receive(size(max_bytes), timeout(timeout_ms))
  }

  receive_sync(max_bytes, timeout_ms) {
    return this.#inner.receive_sync(size(max_bytes), timeout(timeout_ms))
  }

  close() {
    this.#inner.close()
  }

  close_async() {
    return this.#inner.close_async()
  }
}

module.exports = { Server, Connection }
