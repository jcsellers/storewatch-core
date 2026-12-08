# CLAUDE.md — storewatch-core

Shared code for the StoreWatch Tools Apify actors (`jcsellers/*`). Public, so
actor builds can install it from a release archive and anyone can read how the
actors treat sites. Every actor inherits a bug here, so the bar is higher than
in the actors: 100% coverage, strict pyright, and no change to behaviour
without a test that states it.

## The rule that is not negotiable

**Read what a site lets any bot read, as ourselves, and stop when it says
no.** This is the StoreWatch Tools access rule, changed by the owner on
2026-11-26 from "only what a site serves to any visitor, plain requests only".

- **Web pages:** robots.txt is asked first, and only the rules for
  `User-agent: *` (or our own name) count. A site that allows Googlebot but
  not everyone is closed to us.
- **APIs and feeds published for programs** (Apple's lookup API, job-board
  embed APIs, RDAP, DNS-over-HTTPS) are used as documented, within their
  published limits.
- **Official APIs that need a key** are allowed only with a key the buyer
  brings, under the buyer's own agreement with that platform. We never lend
  our own account or key.
- **As ourselves:** an honest User-Agent that names us. No proxies, no
  rotating identities, no cookies or logins, no CAPTCHA solving, no stealth
  or fingerprint evasion.
- **No means no:** a 401/403, a bot challenge (Cloudflare, DataDome and the
  like) or a robots.txt disallow ends that site for the run. It is reported
  (`blocked`, `disallowed_by_robots`) and unbilled, and never retried with a
  different identity.
- **A headless browser is allowed** to render pages robots.txt allows, as a
  plain browser that says what it is. Never to get past a refusal.
- **Read the terms before building around one site.** If a site's terms
  forbid automated access, we do not build for it, whatever robots.txt says.
- **Business data, not people.** No profiles of people and no personal
  contact details collected in bulk. Contacts a company publishes for itself
  (info@, a sales line, its social accounts) are business data.

The 2025 Google and Reddit suits against scraping vendors were brought over
circumventing blocks and hiding identities, and the owner is a federal
employee. A feature that needs any of the banned things is a feature we do
not build, and a refusal shown as `blocked` is the correct outcome, not a bug
to engineer around.

**This library** encodes that rule in `access.py` (identity, cookies, proxies,
robots.txt, refusals, retries) and `pacing.py` (one request start per second,
or the site's Crawl-delay, per site). Each actor's own `http.py` stays the only
module that sends requests and keeps its `tests/test_policy.py` pins. Never
add an option that loosens the rule: no proxy setting, no cookie jar that keeps
cookies, no switch that retries a refusal, no way to send another User-Agent.

## Releasing

1. Change the code with its test; `make verify`.
2. Bump the version in `pyproject.toml` and `src/storewatch/__init__.py`; push.
3. Actors pin that commit's archive (`archive/<40-character commit>.tar.gz`):
   no git needed in the build image, and a commit cannot be moved like a tag.
   A tag is optional, for people reading the repo.
4. `uv run python scripts/bump.py <commit> ../<actor> ...`, then `make verify`,
   commit and push in each actor. Each moves on its own CI run.

## Scaffolding

`template/` holds the files every actor repo shares (CI, dependency audit,
Dependabot, pre-commit, module size check). `scripts/sync_template.py ../*`
reports drift; `--write` copies the template over. A repo that needs its own
copy lists the path in `.template-keep`.

## Before you push

Run `make verify`. CI runs exactly that.
