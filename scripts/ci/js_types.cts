import ipc = require('taunicorn')

export async function connect(endpoint: string): Promise<ipc.Connection> {
  const connection = await ipc.Client.connectPrivate(endpoint)
  const reply: Buffer | null = await connection.receive(1)
  if (reply) await connection.send(reply)
  // @ts-expect-error The CommonJS declaration must reject non-Buffer payloads.
  await connection.send('not bytes')
  return connection
}
