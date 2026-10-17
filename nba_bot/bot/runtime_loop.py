"""Explicit event-loop selection shared by production and the isolated stand."""
import asyncio


def run(coroutine, *, backend='asyncio'):
    if backend == 'asyncio':
        return asyncio.run(coroutine)
    if backend != 'uvloop':
        coroutine.close()
        raise ValueError('Unknown event-loop backend')
    try:
        import uvloop
    except ImportError as exc:
        coroutine.close()
        raise RuntimeError('BOT_EVENT_LOOP=uvloop requires the Linux uvloop dependency') from exc
    return uvloop.run(coroutine)
