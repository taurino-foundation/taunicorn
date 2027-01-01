import type { Buffer } from 'node:buffer'

/** A private local listener. Closing it leaves accepted streams alive. */
export declare class Server {
  private constructor()
  /** Bind a private listener at endpoint (1–64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Wait up to timeout_ms milliseconds, including time in the I/O queue. */
  static listen(endpoint: string, timeout_ms: number): Promise<Server>
  /** Bind a private listener at endpoint (1–64 ASCII letters, digits, dot, underscore or hyphen; no leading dot). Block up to timeout_ms milliseconds, including time in the I/O queue. */
  static listen_sync(endpoint: string, timeout_ms: number): Server
  /** Wait for an authenticated connection. Closing the listener interrupts pending accepts. Wait up to timeout_ms milliseconds, including time in the I/O queue. */
  accept(timeout_ms: number): Promise<Connection>
  /** Wait for an authenticated connection. Closing the listener interrupts pending accepts. Block up to timeout_ms milliseconds, including time in the I/O queue. */
  accept_sync(timeout_ms: number): Connection
  /** Signal cancellation and release this handle. Safe to repeat; never waits for a drain. */
  close(): void
  /** Signal cancellation asynchronously. No delivery acknowledgement is implied. */
  close_async(): Promise<void>
}

/** An ordered, full-duplex stream. Reads and writes may progress independently. */
export declare class Connection {
  private constructor()
  /** Open a stream to a same-account endpoint without retrying a failed connection. Wait up to timeout_ms milliseconds, including time in the I/O queue. */
  static connect(endpoint: string, timeout_ms: number): Promise<Connection>
  /** Open a stream to a same-account endpoint without retrying a failed connection. Block up to timeout_ms milliseconds, including time in the I/O queue. */
  static connect_sync(endpoint: string, timeout_ms: number): Connection
  /** Write all data (0–16 MiB) in order. A cancelled partial write closes the stream. Wait up to timeout_ms milliseconds, including time in the I/O queue. */
  send(data: Buffer, timeout_ms: number): Promise<void>
  /** Write all data (0–16 MiB) in order. A cancelled partial write closes the stream. Block up to timeout_ms milliseconds, including time in the I/O queue. */
  send_sync(data: Buffer, timeout_ms: number): void
  /** Read up to max_bytes (1–65536). Short reads are normal; an empty result means EOF. Wait up to timeout_ms milliseconds, including time in the I/O queue. */
  receive(max_bytes: number, timeout_ms: number): Promise<Buffer>
  /** Read up to max_bytes (1–65536). Short reads are normal; an empty result means EOF. Block up to timeout_ms milliseconds, including time in the I/O queue. */
  receive_sync(max_bytes: number, timeout_ms: number): Buffer
  /** Signal cancellation and release this handle. Safe to repeat; never waits for a drain. */
  close(): void
  /** Signal cancellation asynchronously. No delivery acknowledgement is implied. */
  close_async(): Promise<void>
}

declare const ipc: { Server: typeof Server; Connection: typeof Connection }
export default ipc
