"""Batched delivery keeps the spending limit exact."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from storewatch.batching import BatchSink


async def test_rows_go_out_in_batches_and_the_rest_on_flush() -> None:
    sent: list[tuple[int, str | None]] = []

    async def send(rows: list[dict[str, Any]], event: str | None) -> None:
        sent.append((len(rows), event))

    sink = BatchSink(send, lambda e: Decimal("0.0005"), lambda: Decimal(1), size=3)
    for i in range(7):
        assert await sink.push({"i": i}, "email")
    await sink.push({"u": 1}, None)
    assert sent == [(3, "email"), (3, "email")]
    await sink.flush()
    assert sent[2:] == [(1, "email"), (1, None)]
    await sink.flush()  # nothing left: no empty pushes
    assert len(sent) == 4


async def test_buffered_rows_count_against_the_limit() -> None:
    charged = Decimal(0)

    async def send(rows: list[dict[str, Any]], event: str | None) -> None:
        nonlocal charged
        charged += Decimal("0.5") * len(rows)

    sink = BatchSink(send, lambda e: Decimal("0.5"), lambda: Decimal("1.0") - charged, size=10)
    assert sink.can_afford("email")
    await sink.push({}, "email")
    assert sink.can_afford("email")
    await sink.push({}, "email")
    assert not sink.can_afford("email")  # two rows still buffered use the whole budget
    await sink.flush()
    assert charged == Decimal("1.0") and not sink.can_afford("email")


async def test_a_flush_with_nothing_buffered_sends_nothing() -> None:
    sent: list[int] = []

    async def send(rows: list[dict[str, Any]], event: str | None) -> None:
        sent.append(len(rows))

    sink = BatchSink(send, lambda e: Decimal(1), lambda: Decimal(10), size=1)
    await sink.push({"a": 1}, "row")  # sent at once: the batch is full
    sink._rows["row"] = []  # pyright: ignore[reportPrivateUsage]
    await sink.flush()
    assert sent == [1]


async def test_push_rows_accepts_what_the_limit_covers_and_says_when_it_stopped() -> None:
    sent: list[tuple[int, str | None]] = []

    async def send(rows: list[dict[str, Any]], event: str | None) -> None:
        sent.append((len(rows), event))

    sink = BatchSink(send, lambda e: Decimal(1), lambda: Decimal(3), size=100)
    assert sink.can_afford("row", 3) and not sink.can_afford("row", 4)
    assert await sink.push_rows([{"i": 1}, {"i": 2}], "row") == (2, False)
    assert await sink.push_rows([{"i": 3}, {"i": 4}], "row") == (1, True)
    assert await sink.push_rows([{"f": 1}] * 5, None) == (5, False)
    await sink.flush()
    assert sorted(sent, key=str) == sorted([(3, "row"), (5, None)], key=str)


async def test_rows_sink_gives_the_list_interface() -> None:
    from storewatch.batching import RowsSink

    async def send(rows: list[dict[str, Any]], event: str | None) -> None:
        pass

    rows = RowsSink(BatchSink(send, lambda e: Decimal(1), lambda: Decimal(1)))
    assert await rows.push([{"a": 1}, {"a": 2}], "row") == (1, True)
