"""The StoreWatch Tools access rule, as code every actor's ``http.py`` builds on.

Read what a site lets any bot read, as ourselves, and stop when it says no:

* An honest User-Agent that names the actor. No proxies (the client ignores
  proxy settings in the environment, which would change who we appear to be)
  and no cookies (the jar refuses every cookie a site sets).
* robots.txt is asked first, and only the rules for ``User-agent: *`` or our
  own name count (RFC 9309, wildcards included, via Protego).
* A 401 or 403, or a bot challenge (``cf-mitigated: challenge``) whatever its
  status, is a refusal: it is reported and never retried under another identity.
* A 429 or 5xx may be retried a small, fixed number of times with a capped wait.

Each actor keeps its own ``http.py`` as the only module that sends requests;
these are the pieces that encode the rule, so a fix here reaches every actor.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http.cookiejar import CookieJar, DefaultCookiePolicy

import httpx
from protego import Protego

Sleep = Callable[[float], Awaitable[None]]

REFUSED_CODES = (401, 403)
DEFAULT_MAX_RETRY_AFTER = 30.0


async def real_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


def user_agent(robot_name: str, version: str, purpose: str) -> str:
    """``Name/version (+https://apify.com; purpose)``: who we are and why we read."""
    if not robot_name or any(c.isspace() or c == "/" for c in robot_name):
        raise ValueError(f"robot name must be one token: {robot_name!r}")
    if not purpose.strip():
        raise ValueError("say what the actor reads")
    return f"{robot_name}/{version} (+https://apify.com; {purpose.strip()})"


def no_cookies() -> CookieJar:
    """A jar that refuses every cookie. Pass it as a jar: httpx copies a Cookies object into a default jar."""
    return CookieJar(policy=DefaultCookiePolicy(allowed_domains=[]))


def make_client(
    agent: str,
    *,
    accept: str = "*/*",
    timeout: float = 20.0,
    follow_redirects: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.AsyncClient:
    """The one client shape every actor uses: our own name, no cookies, no environment proxy.

    ``follow_redirects`` defaults to False: an actor that reads robots.txt on
    every redirect hop follows them itself.
    """
    extra = {k.lower(): v for k, v in (headers or {}).items()}
    if "user-agent" in extra or "cookie" in extra:
        raise ValueError("the User-Agent is set from `agent`, and no cookie is ever sent")
    return httpx.AsyncClient(
        headers={"User-Agent": agent, "Accept": accept, **(headers or {})},
        timeout=httpx.Timeout(timeout),
        follow_redirects=follow_redirects,
        trust_env=False,
        cookies=no_cookies(),
        transport=transport,
    )


def is_challenge(response: httpx.Response) -> bool:
    """A bot challenge page (Cloudflare marks it ``cf-mitigated: challenge``). It is a refusal."""
    return response.headers.get("cf-mitigated", "").strip().lower() == "challenge"


def is_refusal(response: httpx.Response) -> bool:
    """The site said no: never retried, never asked again under another identity."""
    return response.status_code in REFUSED_CODES or is_challenge(response)


def should_retry(response: httpx.Response) -> bool:
    """Slow down or server trouble, and not a refusal: worth a capped retry."""
    code = response.status_code
    return not is_challenge(response) and (code == 429 or code >= 500)


def parse_retry_after(value: str | None, now: datetime | None = None) -> float | None:
    """Seconds from a Retry-After header: a number, or an HTTP date (RFC 9110). None if neither."""
    if not value or not value.strip():
        return None
    text = value.strip()
    try:
        seconds = float(text)
    except ValueError:
        try:
            target = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
        if target.tzinfo is None:
            target = target.replace(tzinfo=UTC)
        return max(0.0, (target - (now or datetime.now(UTC))).total_seconds())
    return seconds if math.isfinite(seconds) else None


def retry_wait(
    response: httpx.Response,
    attempt: int,
    cap: float = DEFAULT_MAX_RETRY_AFTER,
    now: datetime | None = None,
) -> float:
    """Seconds to wait before retry ``attempt`` (0-based): Retry-After if given, else 2, 4, 6..., capped."""
    wait = parse_retry_after(response.headers.get("retry-after"), now)
    if wait is None:
        wait = 2.0 * (attempt + 1)
    return max(0.0, min(wait, cap))


class Robots:
    """One site's robots.txt rules for us. ``None`` rules means the site set none (allow all)."""

    def __init__(self, robot_name: str, rules: Protego | None) -> None:
        self._name = robot_name
        self._rules = rules

    def allows(self, url: str) -> bool:
        return self._rules is None or self._rules.can_fetch(url, self._name)

    def crawl_delay(self) -> float:
        delay = self._rules.crawl_delay(self._name) if self._rules is not None else None
        return float(delay) if delay else 0.0

    def sitemaps(self) -> list[str]:
        return list(self._rules.sitemaps) if self._rules is not None else []


def robots_from(robot_name: str, response: httpx.Response | None, body: bytes) -> Robots | None:
    """The rules a robots.txt answer sets for us; None when nothing on the site may be read for now.

    RFC 9309: a 4xx robots.txt means no rules; a 5xx, a challenge or no answer
    means nothing should be read until it can be. A 401 or 403 is a 4xx here,
    as the RFC says, but the page read that follows will be refused anyway.
    """
    if response is None or response.status_code >= 500 or is_challenge(response):
        return None
    if response.status_code >= 400:
        return Robots(robot_name, None)
    if response.status_code != 200:
        return None
    return Robots(robot_name, Protego.parse(body.decode("utf-8", errors="replace")))
