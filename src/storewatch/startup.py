"""Start the Actor and read its input without hanging the run.

On 2026-12-09 two runs of two different actors (shopify-app-watch at 11:17 UTC,
appstore-review-monitor at 14:44 UTC) logged ``Initializing Actor`` and then
nothing for the whole 300 seconds, until Apify marked them TIMED-OUT. The next
log line is our own, so the stall is inside the SDK's start-up (the platform
event connection, the charging manager, the input read) or the API call behind
it. A TIMED-OUT run counts as a failed run in the Store and in Apify's daily
test, and a retry takes a second or two.

``started`` gives the SDK's start 30 seconds, then tries once more (the SDK
undoes a start that is cancelled, and a second start works: ``tests`` shows it
against the real SDK). A second stall raises :class:`StartupStalled`, so the run
fails in about a minute with a message that says what happened, not after five
minutes with none. ``bounded`` does the same for any one call, such as the input read.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from types import TracebackType
from typing import Any, Protocol

ATTEMPT_SECONDS = 30.0
ATTEMPTS = 2
log = logging.getLogger("storewatch.startup")


class StartupStalled(RuntimeError):
    """A start-up step made no progress on any attempt."""


class _Context(Protocol):
    async def __aenter__(self) -> Any: ...
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        exc_traceback: TracebackType | None,
        /,
    ) -> Any: ...


async def bounded[T](
    call: Callable[[], Awaitable[T]],
    what: str,
    *,
    seconds: float = ATTEMPT_SECONDS,
    attempts: int = ATTEMPTS,
) -> T:
    """``await call()``, cancelled and tried again if it takes longer than ``seconds``.

    Only for steps that are safe to repeat: reading input, starting the Actor.
    Any error other than a stall is raised at once, unchanged.
    """
    for attempt in range(1, attempts + 1):
        try:
            return await asyncio.wait_for(call(), seconds)
        except TimeoutError:
            if attempt == attempts:
                raise StartupStalled(
                    f"{what} made no progress in {seconds:g}s on each of {attempts} tries; "
                    "Apify's platform did not answer"
                ) from None
            log.warning("%s made no progress in %gs; trying again", what, seconds)
    raise AssertionError("attempts must be at least 1")  # pragma: no cover


@asynccontextmanager
async def started(
    actor: _Context, *, seconds: float = ATTEMPT_SECONDS, attempts: int = ATTEMPTS
) -> AsyncGenerator[Any]:
    """``async with started(Actor):`` in place of ``async with Actor:``."""
    await bounded(actor.__aenter__, "Starting the Actor", seconds=seconds, attempts=attempts)
    async with AsyncExitStack() as stack:
        stack.push_async_exit(actor)
        yield actor
