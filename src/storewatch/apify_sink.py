"""A BatchSink wired to the Apify SDK: the run's prices, its spending limit, its dataset.

``Actor.push_data`` with ``charged_event_name`` charges one event per row it
delivers. The sink only sends rows the limit already covers, so the platform
never has to refuse a charge.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, cast

from apify import Actor

from storewatch.batching import BATCH_SIZE, BatchSink


def _price(event: str) -> Decimal:
    return Actor.get_charging_manager().get_pricing_info().per_event_prices.get(event, Decimal(0))


def _remaining() -> Decimal:
    manager = Actor.get_charging_manager()
    return manager.get_pricing_info().max_total_charge_usd - manager.calculate_total_charged_amount()


async def _send(rows: list[dict[str, Any]], event: str | None) -> None:
    if event is None:
        await cast(Any, Actor).push_data(rows)
    else:
        await cast(Any, Actor).push_data(rows, charged_event_name=event)


def apify_sink(size: int = BATCH_SIZE) -> BatchSink:
    """Rows to the run's default dataset in batches. Call ``flush()`` before the run ends."""
    return BatchSink(_send, _price, _remaining, size)
