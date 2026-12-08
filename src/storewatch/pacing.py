"""At most one request start per ``delay`` seconds to any one site, however many run at once.

Actors read several sites side by side. A per-site "last request" timestamp on
its own breaks under concurrency: two tasks read the same timestamp, both see
no wait, and both fire. So each site gets a lock, and the wait and the new
timestamp happen under it. Sites never wait on each other.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

Sleep = Callable[[float], Awaitable[None]]


class HostPacer:
    def __init__(
        self,
        delay: float = 1.0,
        sleep: Sleep | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._delay = delay
        self._sleep: Sleep = sleep or asyncio.sleep
        self._clock = clock
        self._last: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def wait(self, host: str, delay: float | None = None) -> None:
        """Return when a request to ``host`` may start.

        ``delay`` (a site's Crawl-delay) can raise the gap, never lower it.
        """
        key = host.lower()
        gap = max(self._delay, delay or 0.0)
        async with self._locks.setdefault(key, asyncio.Lock()):
            if key in self._last:
                wait = self._last[key] + gap - self._clock()
                if wait > 0:
                    await self._sleep(wait)
            self._last[key] = self._clock()
