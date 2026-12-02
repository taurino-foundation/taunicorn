import { __napiBindingTarget, Client, type Connection, Server } from 'taunicorn'

export const bindingTarget: 'native' | 'wasm32-wasi' | 'wasm32-wasip1' = __napiBindingTarget

export async function open(endpoint: string): Promise<Connection> {
  const listening: Promise<Server> = Server.listenPrivate(endpoint)
  await listening
  const connection = await Client.connectPrivate(endpoint)
  const reply: Buffer | null = await connection.receive(1)
  if (reply) await connection.send(reply)
  // @ts-expect-error The public declaration must reject non-Buffer payloads.
  await connection.send('not bytes')
  return connection
}
