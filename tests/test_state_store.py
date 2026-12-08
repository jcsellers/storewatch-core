"""A refused memory store must not fail the run (Apify's tester hit this on 2026-11-20)."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from apify_client.errors import ApifyApiError, ForbiddenError

from storewatch.state_store import MemoryOnlyStore, open_state_store


def refusal() -> ApifyApiError:
    """The error from the failed run's log, built the way the Apify client builds it."""
    body = {
        "error": {
            "type": "insufficient-permissions",
            "message": "Insufficient permissions for the key-value store.",
        }
    }
    error = ApifyApiError(
        httpx.Response(403, json=body), 1, method="POST", url="https://api.apify.com/v2/key-value-stores"
    )
    assert isinstance(error, ForbiddenError)
    return error


async def test_a_refused_named_store_falls_back_to_memory_for_this_run() -> None:
    async def refuse(**_: Any) -> Any:
        raise refusal()

    store, remembered = await open_state_store(refuse, "state")
    assert isinstance(store, MemoryOnlyStore) and remembered is False
    await store.set_value("k", {"a": 1})
    assert await store.get_value("k") == {"a": 1} and await store.get_value("missing") is None


async def test_the_named_store_is_used_when_allowed() -> None:
    sentinel = object()
    names: list[str] = []

    async def allow(**kwargs: Any) -> Any:
        names.append(kwargs["name"])
        return sentinel

    assert await open_state_store(allow, "state") == (sentinel, True)
    assert names == ["state"]


async def test_other_errors_still_fail_the_run() -> None:
    async def broken(**_: Any) -> Any:
        raise RuntimeError("platform down")

    with pytest.raises(RuntimeError):
        await open_state_store(broken, "state")
