"""The Apify wiring: prices and limit from the charging manager, rows to push_data."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from storewatch import apify_sink


class FakeActor:
    def __init__(self) -> None:
        self.pushed: list[tuple[int, str | None]] = []
        self.charged = Decimal("0.40")

    def get_charging_manager(self) -> Any:
        info = SimpleNamespace(per_event_prices={"row": Decimal("0.10")}, max_total_charge_usd=Decimal(1))
        return SimpleNamespace(
            get_pricing_info=lambda: info, calculate_total_charged_amount=lambda: self.charged
        )

    async def push_data(self, rows: list[dict[str, Any]], charged_event_name: str | None = None) -> None:
        self.pushed.append((len(rows), charged_event_name))


async def test_the_sink_uses_the_runs_prices_limit_and_dataset(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeActor()
    monkeypatch.setattr(apify_sink, "Actor", fake)
    sink = apify_sink.apify_sink(size=10)
    assert await sink.push_rows([{"a": i} for i in range(9)], "row") == (6, True)  # $0.60 left: six rows
    assert await sink.push_rows([{"x": 1}], None) == (1, False)
    assert sink.can_afford("free") and not sink.can_afford("row")
    await sink.flush()
    assert sorted(fake.pushed, key=str) == sorted([(6, "row"), (1, None)], key=str)
