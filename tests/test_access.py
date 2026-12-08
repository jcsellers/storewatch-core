"""The access rule: our own name, no cookies, no proxies, robots.txt per RFC 9309, no means no."""

from __future__ import annotations

import httpx
import pytest

from storewatch.access import (
    Robots,
    is_challenge,
    is_refusal,
    make_client,
    parse_retry_after,
    real_sleep,
    retry_wait,
    robots_from,
    should_retry,
    user_agent,
)

AGENT = user_agent("TestBot", "0.1", "reads what robots.txt allows")


def test_user_agent_names_us_and_says_why() -> None:
    assert AGENT == "TestBot/0.1 (+https://apify.com; reads what robots.txt allows)"
    with pytest.raises(ValueError):
        user_agent("Test Bot", "0.1", "x")
    with pytest.raises(ValueError):
        user_agent("TestBot", "0.1", " ")


async def test_client_sends_our_name_and_keeps_no_cookies() -> None:
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, headers={"set-cookie": "session=abc; Path=/"}, text="ok")

    async with make_client(AGENT, transport=httpx.MockTransport(answer)) as client:
        await client.get("https://example.com/a")
        await client.get("https://example.com/b")
    assert all(r.headers["user-agent"] == AGENT for r in seen)
    assert "cookie" not in seen[1].headers
    assert not list(client.cookies.jar)


def test_client_ignores_environment_proxies_and_follows_no_redirects_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:8080")
    client = make_client(AGENT)
    assert client.trust_env is False
    assert client.follow_redirects is False


@pytest.mark.parametrize("header", ["User-Agent", "cookie"])
def test_client_refuses_a_second_identity_or_a_cookie(header: str) -> None:
    with pytest.raises(ValueError):
        make_client(AGENT, headers={header: "x"})


def _response(code: int, **headers: str) -> httpx.Response:
    return httpx.Response(code, headers=headers)


def test_a_challenge_or_401_403_is_a_refusal_and_never_retried() -> None:
    challenge = _response(503, **{"cf-mitigated": "Challenge"})
    assert is_challenge(challenge) and is_refusal(challenge) and not should_retry(challenge)
    for code in (401, 403):
        assert is_refusal(_response(code)) and not should_retry(_response(code))
    assert should_retry(_response(429)) and should_retry(_response(502))
    assert not should_retry(_response(404)) and not is_refusal(_response(200))


def test_retry_wait_uses_retry_after_and_is_capped() -> None:
    assert retry_wait(_response(429, **{"retry-after": "5"}), 0) == 5.0
    assert retry_wait(_response(429, **{"retry-after": "3600"}), 0) == 30.0
    assert retry_wait(_response(429, **{"retry-after": "-4"}), 0) == 0.0
    assert [retry_wait(_response(503), n) for n in range(3)] == [2.0, 4.0, 6.0]


RULES = b"""
User-agent: Googlebot
Allow: /

User-agent: *
Disallow: /private
Disallow: /*?q=
Crawl-delay: 3
Sitemap: https://example.com/sitemap.xml
"""


def test_only_rules_for_everyone_or_our_name_count() -> None:
    robots = robots_from("TestBot", _response(200), RULES)
    assert robots is not None
    assert robots.allows("https://example.com/shop")
    assert not robots.allows("https://example.com/private/x")  # Googlebot's allowance is not ours
    assert not robots.allows("https://example.com/search?q=shoes")  # wildcards
    assert robots.crawl_delay() == 3.0
    assert robots.sitemaps() == ["https://example.com/sitemap.xml"]
    named = robots_from("TestBot", _response(200), b"User-agent: TestBot\nDisallow: /\n")
    assert named is not None and not named.allows("https://example.com/")


def test_robots_answers_follow_rfc_9309() -> None:
    missing = robots_from("TestBot", _response(404), b"")
    assert missing is not None and missing.allows("https://example.com/x")
    assert missing.crawl_delay() == 0.0 and missing.sitemaps() == []
    assert robots_from("TestBot", None, b"") is None  # no answer
    assert robots_from("TestBot", _response(503), b"") is None  # server trouble
    assert robots_from("TestBot", _response(200, **{"cf-mitigated": "challenge"}), RULES) is None
    assert robots_from("TestBot", _response(301), b"") is None  # a hop the caller should have followed


def test_robots_with_no_rules_allows_everything() -> None:
    assert Robots("TestBot", None).allows("https://example.com/anything")


async def test_real_sleep_sleeps() -> None:
    await real_sleep(0)


def test_retry_after_may_be_an_http_date() -> None:
    from datetime import UTC, datetime

    now = datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)
    assert parse_retry_after("Tue, 08 Dec 2026 12:00:25 GMT", now) == 25.0
    assert parse_retry_after("Tue, 08 Dec 2026 11:00:00 GMT", now) == 0.0
    assert parse_retry_after("2026-12-08 12:00:25", now) is None  # not an HTTP date
    assert parse_retry_after("nan", now) is None and parse_retry_after(" ", now) is None
    naive = parse_retry_after("Tue, 08 Dec 2026 12:00:10 -0000", now)
    assert naive == 10.0
    assert parse_retry_after("Tue, 08 Dec 2099 12:00:00 GMT") is not None  # uses the real clock
    dated = _response(503, **{"retry-after": "Tue, 08 Dec 2026 12:00:05 GMT"})
    assert retry_wait(dated, 0, now=now) == 5.0
