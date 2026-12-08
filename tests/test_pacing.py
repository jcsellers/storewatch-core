"""One request start per delay per site, even with many tasks; other sites never wait."""

from __future__ import annotations

import asyncio

from storewatch.pacing import HostPacer


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        await asyncio.sleep(0)  # let the other tasks try to jump the queue
        self.now += seconds


async def test_concurrent_requests_to_one_site_are_spaced() -> None:
    fake = FakeClock()
    pacer = HostPacer(1.0, fake.sleep, fake.clock)
    starts: list[float] = []

    async def one() -> None:
        await pacer.wait("Example.com")
        starts.append(fake.now)

    await asyncio.gather(*(one() for _ in range(4)))
    assert starts == [0.0, 1.0, 2.0, 3.0]


async def test_other_sites_do_not_wait() -> None:
    fake = FakeClock()
    pacer = HostPacer(1.0, fake.sleep, fake.clock)
    for host in ("a.com", "b.com", "c.com"):
        await pacer.wait(host)
    assert fake.slept == []


async def test_a_crawl_delay_raises_the_gap_but_never_lowers_it() -> None:
    fake = FakeClock()
    pacer = HostPacer(1.0, fake.sleep, fake.clock)
    await pacer.wait("a.com")
    await pacer.wait("a.com", delay=5.0)
    await pacer.wait("a.com", delay=0.1)
    assert fake.slept == [5.0, 1.0]


async def test_defaults_use_the_real_clock() -> None:
    pacer = HostPacer(0.0)
    await pacer.wait("a.com")
    await pacer.wait("a.com")
