// SPDX-License-Identifier: MIT OR Apache-2.0
// Copy into an independent consumer: a checkout self-import must not pass.
import assert from 'node:assert/strict'
import { realpathSync } from 'node:fs'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import * as api from 'taunicorn'

const require = createRequire(import.meta.url)
const directory = new URL('./node_modules/taunicorn/', import.meta.url)
const installed = (file) => fileURLToPath(new URL(file, directory))
assert.equal(realpathSync(require.resolve('taunicorn/package.json')), installed('package.json'))
assert.equal(realpathSync(require.resolve('taunicorn')), installed('bindings/javascript/index.cjs'))
assert.equal(realpathSync(new URL(import.meta.resolve('taunicorn'))), installed('bindings/javascript/index.js'))
const metadata = require('taunicorn/package.json')
assert.equal(metadata.name, 'taunicorn')
assert.deepEqual(Object.keys(api).sort(), ['Connection', 'Server', 'default'])
assert.equal(api.default, require('taunicorn'))
assert.equal(api.Server, api.default.Server)
assert.equal(api.Connection, api.default.Connection)
console.log(`Installed ${metadata.name}@${metadata.version}: ESM and CommonJS OK`)
