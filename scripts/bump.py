"""Move actor repos to a released version of storewatch-core.

    uv run python scripts/bump.py 0.2.0 ../contact-checker ../feed-monitor

Rewrites the pin in each repo's pyproject.toml and relocks with uv. Commit,
`make verify` and push each repo yourself: each version change gets its own CI run.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

URL = "https://github.com/jcsellers/storewatch-core/archive/refs/tags/v{version}.tar.gz"
PIN = re.compile(r'"storewatch-core @ [^"]+"')


def pin(version: str) -> str:
    return f'"storewatch-core @ {URL.format(version=version)}"'


def bump(pyproject: str, version: str) -> str:
    if not PIN.search(pyproject):
        raise ValueError("no storewatch-core dependency to bump")
    return PIN.sub(pin(version), pyproject)


def main(argv: list[str]) -> int:
    if len(argv) < 2 or not re.fullmatch(r"\d+\.\d+\.\d+", argv[0]):
        print(__doc__)
        return 2
    version, repos = argv[0], [Path(a) for a in argv[1:]]
    for repo in repos:
        path = repo / "pyproject.toml"
        path.write_text(bump(path.read_text(), version))
        subprocess.run(  # noqa: S603
            [shutil.which("uv") or "uv", "lock", "--upgrade-package", "storewatch-core"], cwd=repo, check=True
        )
        print(f"{repo.name}: storewatch-core {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
