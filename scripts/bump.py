"""Move actor repos to a released commit of storewatch-core.

    uv run python scripts/bump.py <40-character commit> ../contact-checker ../feed-monitor

Actors pin the archive of one commit: it needs no git in the build image and,
unlike a tag, can never be moved. Rewrites the pin in each repo's pyproject.toml
and relocks with uv. Commit, `make verify` and push each repo yourself: each
change gets its own CI run.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

URL = "https://github.com/jcsellers/storewatch-core/archive/{commit}.tar.gz"
PIN = re.compile(r'"storewatch-core @ [^"]+"')


def pin(commit: str) -> str:
    return f'"storewatch-core @ {URL.format(commit=commit)}"'


def bump(pyproject: str, commit: str) -> str:
    if not PIN.search(pyproject):
        raise ValueError("no storewatch-core dependency to bump")
    return PIN.sub(pin(commit), pyproject)


def main(argv: list[str]) -> int:
    if len(argv) < 2 or not re.fullmatch(r"[0-9a-f]{40}", argv[0]):
        print(__doc__)
        return 2
    commit, repos = argv[0], [Path(a) for a in argv[1:]]
    for repo in repos:
        path = repo / "pyproject.toml"
        path.write_text(bump(path.read_text(), commit))
        subprocess.run(  # noqa: S603
            [shutil.which("uv") or "uv", "lock", "--upgrade-package", "storewatch-core"], cwd=repo, check=True
        )
        print(f"{repo.name}: storewatch-core {commit[:7]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
