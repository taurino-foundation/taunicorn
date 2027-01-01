// SPDX-License-Identifier: MIT OR Apache-2.0
import { Connection, Server } from 'taunicorn'

export function operations(asynchronous: boolean, ms: number) {
  return {
    listen: (name: string) => (asynchronous ? Server.listen(name, ms) : Server.listen_sync(name, ms)),
    connect: (name: string) => (asynchronous ? Connection.connect(name, ms) : Connection.connect_sync(name, ms)),
    accept: (server: Server) => (asynchronous ? server.accept(ms) : server.accept_sync(ms)),
    send: (peer: Connection, data: Buffer) => (asynchronous ? peer.send(data, ms) : peer.send_sync(data, ms)),
    receive: (peer: Connection, size: number) => (asynchronous ? peer.receive(size, ms) : peer.receive_sync(size, ms)),
    close: (handle: Connection | Server) => (asynchronous ? handle.close_async() : handle.close()),
  }
}
