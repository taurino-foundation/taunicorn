# SPDX-License-Identifier: MIT OR Apache-2.0
import os
from contextlib import ExitStack, closing
from uuid import uuid4

import pytest
import taunicorn as ipc

T = 5000


@pytest.mark.parametrize("name", [".hidden", "a" * 65, "local peer", "caf\u00e9"])
async def test_endpoint_rules_apply_to_both_roles(name):
    with pytest.raises(RuntimeError, match="^INVALID_ARGUMENT$"):
        ipc.Server.listen_sync(name, T).close()
    with pytest.raises(RuntimeError, match="^INVALID_ARGUMENT$"):
        (await ipc.Connection.connect(name, T)).close()


@pytest.mark.skipif(os.name != "posix", reason="Unix domain sockets only")
@pytest.mark.parametrize("runtime", [None, "."])
def test_unix_requires_an_absolute_runtime(monkeypatch, runtime):
    if runtime is None:
        monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    else:
        monkeypatch.setenv("XDG_RUNTIME_DIR", runtime)
    name = uuid4().hex
    with pytest.raises(RuntimeError, match="^ACCESS_DENIED$"):
        ipc.Server.listen_sync(name, T).close()
    with pytest.raises(RuntimeError, match="^ACCESS_DENIED$"):
        ipc.Connection.connect_sync(name, T).close()


@pytest.mark.skipif(os.name != "nt", reason="Windows named pipes only")
def test_pipe_opening_byte_stays_out_of_application_data():
    name = uuid4().hex.ljust(64, "x")
    with ExitStack() as stack:
        server = stack.enter_context(closing(ipc.Server.listen_sync(name, T)))
        client = stack.enter_context(closing(ipc.Connection.connect_sync(name, T)))
        peer = stack.enter_context(closing(server.accept_sync(T)))
        client.send_sync(b"\x00", T)
        assert peer.receive_sync(1, T) == b"\x00"


@pytest.mark.skipif(os.name != "nt", reason="Windows named pipes only")
def test_busy_pipe_obeys_connect_deadline_without_disturbing_first_client():
    with ExitStack() as stack:
        name = uuid4().hex
        server = stack.enter_context(closing(ipc.Server.listen_sync(name, T)))
        first = stack.enter_context(closing(ipc.Connection.connect_sync(name, T)))
        with pytest.raises(RuntimeError, match="^TIMEOUT$"):
            stack.enter_context(closing(ipc.Connection.connect_sync(name, 40)))
        peer = stack.enter_context(closing(server.accept_sync(T)))
        first.send_sync(b"X", T)
        assert peer.receive_sync(1, T) == b"X"
