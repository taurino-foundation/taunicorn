from inspect import signature

import _taunicorn
import pytest
import taunicorn


@pytest.mark.parametrize("cls", [taunicorn.Server, taunicorn.Connection])
def test_handles_require_a_factory(cls):
    with pytest.raises(TypeError):
        cls()


def test_native_module():
    assert _taunicorn.__spec__.origin.endswith((".pyd", ".so"))
    assert taunicorn._taunicorn is _taunicorn
    assert taunicorn.__all__ == ["Server", "Connection"]
    assert {name for name in vars(_taunicorn) if not name.startswith("_")} == {"Connection", "Server"}
    for name in taunicorn.__all__:
        cls = getattr(taunicorn, name)
        assert cls is getattr(_taunicorn, name)
        assert cls.__doc__
        assert all(getattr(cls, op).__doc__ for op in dir(cls) if not op.startswith("_"))


def test_signatures():
    close = {"close": "(self, /)", "close_async": "(self, /)"}
    methods = {
        taunicorn.Server: {
            "listen": "(endpoint, timeout_ms)",
            "accept": "(self, /, timeout_ms)",
        },
        taunicorn.Connection: {
            "connect": "(endpoint, timeout_ms)",
            "send": "(self, /, data, timeout_ms)",
            "receive": "(self, /, max_bytes, timeout_ms)",
        },
    }
    for cls, operations in methods.items():
        expected = {**close, **operations}
        expected.update({f"{name}_sync": sig for name, sig in operations.items()})
        assert {
            name: str(signature(getattr(cls, name)))
            for name in dir(cls)
            if not name.startswith("_")
        } == expected