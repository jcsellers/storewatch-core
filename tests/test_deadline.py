from __future__ import annotations

from datetime import UTC, datetime

import pytest

from storewatch.deadline import time_left_from

NOW = datetime(2026, 11, 21, 12, 0, 0, tzinfo=UTC)


def test_seconds_left_come_from_the_platform_deadline() -> None:
    left = time_left_from({"ACTOR_TIMEOUT_AT": "2026-11-21T12:05:00.000Z"}, lambda: NOW)
    assert left is not None and left() == 300.0
    legacy = time_left_from({"APIFY_TIMEOUT_AT": "2026-11-21T12:01:00"}, lambda: NOW)
    assert legacy is not None and legacy() == 60.0


def test_no_deadline_or_an_unreadable_one_means_no_limit() -> None:
    assert time_left_from({}, lambda: NOW) is None
    assert time_left_from({"ACTOR_TIMEOUT_AT": "soon"}, lambda: NOW) is None


def test_platform_time_left_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    from storewatch.deadline import platform_time_left

    monkeypatch.delenv("ACTOR_TIMEOUT_AT", raising=False)
    monkeypatch.delenv("APIFY_TIMEOUT_AT", raising=False)
    assert platform_time_left() is None
    monkeypatch.setenv("ACTOR_TIMEOUT_AT", "2999-01-01T00:00:00Z")
    left = platform_time_left()
    assert left is not None and left() > 0
