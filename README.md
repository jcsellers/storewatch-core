Shared code for the StoreWatch Tools Apify actors. It is public so each actor's
build can install it, and so anyone can read how the actors treat the sites
they read.

## What is here

| Module | What it does |
| --- | --- |
| `storewatch.access` | The access rule as code: a User-Agent that names the actor, a client that keeps no cookies and ignores environment proxies, robots.txt read per RFC 9309 where only `User-agent: *` or our own name counts, and a 401, 403 or bot challenge treated as a refusal that is never retried. |
| `storewatch.pacing` | At most one request start per second (or the site's Crawl-delay) to any one site, however many sites a run reads at once. |
| `storewatch.deadline` | Seconds left before Apify stops the run, so a run stops cleanly and lists what it did not reach instead of timing out. |
| `storewatch.state_store` | Opens the named store that keeps memory between runs, and runs without memory when Apify refuses it. |
| `storewatch.collapse` | Holds removals for one run when most of a catalogue disappears at once. |
| `storewatch.batching` | Sends dataset rows in batches while keeping the spending limit exact. |
| `storewatch.apify_sink` | That batching sink wired to the Apify SDK: the run's prices, spending limit and dataset. |

Each actor keeps its own `http.py` as the only module that sends requests,
built on `storewatch.access`.

## Using it in an actor

Pin a released commit in the actor's `pyproject.toml`:

```toml
dependencies = [
    "storewatch-core @ https://github.com/jcsellers/storewatch-core/archive/<commit>.tar.gz",
]
```

An archive link needs no git in the build image, a commit can never be moved
the way a tag can, and each actor moves to a new release on its own, with its
own CI run. `scripts/bump.py` changes the pin in the actor repos you name.

## Shared scaffolding

`template/` holds the files every actor repo should have the same: CI, the
dependency audit, pre-commit, the module size check. `scripts/sync_template.py`
shows which actor repos differ from it and, with `--write`, copies it over.

## Before you push

Run `make verify`: pre-commit, strict pyright, and 100% test coverage. Every
actor inherits this code, so it is held to a higher bar than the actors.
Release by bumping the version in `pyproject.toml` and
`src/storewatch/__init__.py` and pushing; the pushed commit is the release.
