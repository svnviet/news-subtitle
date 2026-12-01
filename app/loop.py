"""Event loop factory for uvicorn (`--loop app.loop:selector_loop_factory`).

uvicorn on Windows defaults to ProactorEventLoop (IOCP). There, a single OSError (WinError 64/10054)
in accept() makes asyncio close the listening socket for good while the process stays alive, so the
service stays "Running" but stops accepting connections. SelectorEventLoop does not do that.
"""
import asyncio


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop()
