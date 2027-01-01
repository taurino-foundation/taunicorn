// SPDX-License-Identifier: MIT OR Apache-2.0
export const IO_MS = 5000
export const ACCEPT_MS = 30_000

export const [role, name] = process.argv.slice(2)
if (process.argv.length !== 4 || (role !== 'server' && role !== 'client')) {
  console.error('usage: node', process.argv[1], 'server|client NAME')
  process.exit(1)
}

// The server also waits for the client's acknowledgement before closing.
export const expected: Buffer = Buffer.from(role === 'server' ? 'client!' : 'server')

export function consume(remaining: Buffer, part: Buffer): Buffer {
  if (!part.length) throw new Error('unexpected EOF')
  if (!remaining.subarray(0, part.length).equals(part)) throw new Error('unexpected message')
  return remaining.subarray(part.length)
}

export function report(error: unknown): void {
  const message = error instanceof Error ? error.message : String(error)
  console.error(`${role}: ${message === 'TIMEOUT' ? 'TIMEOUT (deadline exceeded; not retrying)' : message}`)
  process.exitCode = 1
}
