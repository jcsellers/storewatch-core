"""Deliver rows in batches without ever charging past the buyer's spending limit.

One ``push_data`` call per row costs a round trip each, and charged rows are
pushed under the run's billing lock, so a list of 10,000 addresses on one
domain spent most of its time waiting on single-row pushes. Rows are now
buffered per event and sent in batches. ``can_afford`` counts the cost of the
rows still in the buffer, so the limit holds exactly as before.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from decimal import Decimal
from typing import Any

BATCH_SIZE = 250

Send = Callable[[list[dict[str, Any]], str | None], Awaitable[None]]


class BatchSink:
    def __init__(
        self,
        send: Send,
        price: Callable[[str], Decimal],
        remaining: Callable[[], Decimal],
        size: int = BATCH_SIZE,
    ) -> None:
        self._send, self._price, self._remaining, self._size = send, price, remaining, size
        self._rows: dict[str | None, list[dict[str, Any]]] = {}
        self._pending = Decimal(0)

    def can_afford(self, event: str, count: int = 1) -> bool:
        """Whether ``count`` more ``event`` charges fit the spending limit, buffered rows included."""
        return self._price(event) * count <= self._remaining() - self._pending

    async def push(self, row: dict[str, Any], event: str | None) -> bool:
        rows = self._rows.setdefault(event, [])
        rows.append(row)
        if event is not None:
            self._pending += self._price(event)
        if len(rows) >= self._size:
            await self._flush(event)
        return True

    async def push_rows(self, rows: list[dict[str, Any]], event: str | None) -> tuple[int, bool]:
        """(rows accepted, whether the spending limit stopped the rest), for actors whose sink
        takes a list. Unbilled rows are always accepted; billed ones while the limit covers them."""
        for index, row in enumerate(rows):
            if event is not None and not self.can_afford(event):
                return index, True
            await self.push(row, event)
        return len(rows), False

    async def _flush(self, event: str | None) -> None:
        rows = self._rows.pop(event, [])
        if not rows:
            return
        await self._send(rows, event)
        if event is not None:
            self._pending -= self._price(event) * len(rows)

    async def flush(self) -> None:
        for event in list(self._rows):
            await self._flush(event)


class RowsSink:
    """The list-of-rows sink interface some actors' run loops use, over a BatchSink:
    ``push(rows, event)`` returns (rows accepted, whether the spending limit stopped the rest)."""

    def __init__(self, sink: BatchSink) -> None:
        self._sink = sink

    async def push(self, rows: list[dict[str, Any]], event: str | None) -> tuple[int, bool]:
        return await self._sink.push_rows(rows, event)
