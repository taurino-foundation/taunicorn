import ipc = require('taunicorn')

export function check(endpoint: string) {
  const server: ipc.Server = ipc.Server.listen_sync(endpoint, 1000)
  const _connection: Promise<ipc.Connection> = server.accept(1000)
  // @ts-expect-error CommonJS exports the two classes directly
  const _unexpected = ipc.default
  // @ts-expect-error sync operations also require a timeout
  ipc.Connection.connect_sync(endpoint)
}
