import asyncio
from collections.abc import Callable
from functools import partial


async def run_sync[**P, T](
    function: Callable[P, T], *args: P.args, **kwargs: P.kwargs
) -> T:
    worker = asyncio.get_running_loop().run_in_executor(
        None, partial(function, *args, **kwargs)
    )
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        # The caller retains its admission permit until the worker finishes.
        while not worker.done():
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not worker.cancelled():
            worker.exception()
        raise
