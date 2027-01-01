import ipc, { Connection, Server } from 'taunicorn'

export async function check(endpoint: string, timeout_ms: number) {
  const server: Server = await ipc.Server.listen(endpoint, timeout_ms)
  const client: Connection = Connection.connect_sync(endpoint, timeout_ms)
  const peer: Connection = await server.accept(timeout_ms)
  const data: Buffer = peer.receive_sync(1, timeout_ms)
  const _sent: Promise<void> = client.send(data, timeout_ms)
  const _received: Promise<Buffer> = client.receive(65536, timeout_ms)
  const _written: void = peer.send_sync(data, timeout_ms)
  const _closed: Promise<void> = server.close_async()
  const _stopped: void = client.close()

  const listener: Server = Server.listen_sync(endpoint, timeout_ms)
  const _pending: Promise<Connection> = ipc.Connection.connect(endpoint, timeout_ms)
  const accepted: Connection = listener.accept_sync(timeout_ms)
  const _done: Promise<void> = accepted.close_async()
  const _cancelled: void = listener.close()

  // @ts-expect-error factories require a timeout
  Server.listen(endpoint)
  // @ts-expect-error no direct construction
  new Connection()
  // @ts-expect-error no direct construction
  new Server()
  // @ts-expect-error the caller must supply max_bytes and timeout_ms
  peer.receive(1)
  // @ts-expect-error only Node buffers can be sent
  client.send(new Uint8Array(1), timeout_ms)
  // @ts-expect-error do not expose the private legacy API
  ipc.Client.connect(endpoint)
  // @ts-expect-error automatic camelCase conversion is not public
  listener.acceptSync(timeout_ms)
}
