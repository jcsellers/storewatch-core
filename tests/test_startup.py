"""A start-up that stalls is cancelled and tried again, then fails fast (2026-12-09 hangs)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from storewatch.startup import StartupStalled, bounded, started


class FakeActor:
    """Stalls on the first ``stalls`` starts, then starts normally."""

    def __init__(self, stalls: int = 0) -> None:
        self.stalls = stalls
        self.starts = 0
        self.exits: list[Any] = []

    async def __aenter__(self) -> FakeActor:
        self.starts += 1
        if self.starts <= self.stalls:
            await asyncio.sleep(60)
        return self

    async def __aexit__(self, *exc: Any) -> None:
        self.exits.append(exc[0])


async def test_a_normal_start_runs_the_body_and_leaves_cleanly() -> None:
    actor = FakeActor()
    async with started(actor, seconds=1) as running:
        assert running is actor and actor.exits == []
    assert actor.starts == 1 and actor.exits == [None]


async def test_a_stalled_start_is_tried_again() -> None:
    actor = FakeActor(stalls=1)
    async with started(actor, seconds=0.05):
        pass
    assert actor.starts == 2 and actor.exits == [None]


async def test_a_start_that_stalls_every_time_fails_fast_and_never_runs_the_body() -> None:
    actor = FakeActor(stalls=5)
    ran = False
    message = r"Starting the Actor made no progress in 0\.05s on each of 2 tries"
    with pytest.raises(StartupStalled, match=message):
        async with started(actor, seconds=0.05, attempts=2):
            ran = True  # pragma: no cover - never reached
    assert not ran and actor.starts == 2 and actor.exits == []


async def test_an_error_in_the_body_reaches_the_actor_and_propagates() -> None:
    actor = FakeActor()
    with pytest.raises(ValueError, match="boom"):
        async with started(actor, seconds=1):
            raise ValueError("boom")
    assert actor.exits == [ValueError]


async def test_an_error_while_starting_is_not_retried() -> None:
    class Broken(FakeActor):
        async def __aenter__(self) -> FakeActor:
            self.starts += 1
            raise PermissionError("no")

    actor = Broken()
    with pytest.raises(PermissionError):
        async with started(actor, seconds=1):
            pass  # pragma: no cover - never reached
    assert actor.starts == 1


async def test_bounded_returns_the_value_of_a_call_that_stalls_once() -> None:
    calls = 0

    async def read_input() -> dict[str, int]:
        nonlocal calls
        calls += 1
        if calls == 1:
            await asyncio.sleep(60)
        return {"a": 1}

    assert await bounded(read_input, "Reading the input", seconds=0.05) == {"a": 1}
    assert calls == 2


async def test_bounded_names_the_step_that_never_answered() -> None:
    async def never() -> None:
        await asyncio.sleep(60)

    with pytest.raises(StartupStalled, match="Reading the input made no progress"):
        await bounded(never, "Reading the input", seconds=0.01, attempts=2)


async def test_the_real_sdk_starts_again_after_a_cancelled_start(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The retry only helps if the SDK undoes a cancelled start; it does (apify 4.3.0)."""
    from apify import Actor
    from crawlee.events import LocalEventManager

    monkeypatch.setenv("APIFY_LOCAL_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("CRAWLEE_PURGE_ON_START", "1")
    real = LocalEventManager.__aenter__
    entered = 0

    async def stalls_first(self: LocalEventManager) -> LocalEventManager:
        nonlocal entered
        entered += 1
        if entered == 1:
            await asyncio.sleep(60)
        return await real(self)

    monkeypatch.setattr(LocalEventManager, "__aenter__", stalls_first)
    with pytest.raises(SystemExit) as leaving:  # the SDK ends the process when the Actor exits
        async with started(Actor, seconds=0.5):
            await Actor.set_value("probe", {"ok": 1})
            assert await Actor.get_value("probe") == {"ok": 1}
    assert leaving.value.code == 0 and entered == 2
