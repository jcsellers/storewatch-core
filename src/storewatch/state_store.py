"""Open the store that keeps memory between runs, or run without one.

Memory lives in a named key-value store, because a run's own store is deleted
after the run. Apify is meant to let an Actor with limited permissions create
its named store on a user's first run, but on 2026-11-20 its automated tester
and other users' runs were refused (``ForbiddenError`` on creating the store),
and the whole run failed before reading anything.

A refusal must not fail the run: the modes that deliver everything need no
memory, and the changes mode then treats the run as a first run, which bills
no changes. ``main.py`` says so in the run's status message.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from apify_client.errors import ForbiddenError, UnauthorizedError

NO_MEMORY_NOTE = (
    "Apify did not let this run save memory between runs, so no changes could be "
    "detected and none were charged; this is a platform permission problem, not your input"
)


class MemoryOnlyStore:
    """Stands in for the named store for one run; forgets everything afterwards."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def get_value(self, key: str) -> Any:
        return self._data.get(key)

    async def set_value(self, key: str, value: Any) -> None:
        self._data[key] = value


async def open_state_store(opener: Callable[..., Awaitable[Any]], name: str) -> tuple[Any, bool]:
    """(store, whether it remembers between runs). Errors other than a refusal still fail the run."""
    try:
        return await opener(name=name), True
    except (ForbiddenError, UnauthorizedError):
        return MemoryOnlyStore(), False
