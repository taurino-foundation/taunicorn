# SPDX-License-Identifier: MIT OR Apache-2.0
"""Local same-account streams. Use Server.listen or Connection.connect inside asyncio."""
import _taunicorn as _taunicorn
from _taunicorn import Connection, Server

__all__ = ["Server", "Connection"]  # noqa: RUF022 - shared API order
