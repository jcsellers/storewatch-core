"""Show which actor repos differ from template/, and with --write copy it over.

    uv run python scripts/sync_template.py ../contact-checker ../feed-monitor
    uv run python scripts/sync_template.py --write ../*-monitor

A repo that needs its own copy of a file (website-screenshot installs Chromium
in CI) lists that path, one per line, in `.template-keep` at its root.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "template"
KEEP_FILE = ".template-keep"


def template_files() -> list[Path]:
    return sorted(p.relative_to(TEMPLATE) for p in TEMPLATE.rglob("*") if p.is_file())


def kept(repo: Path) -> set[str]:
    path = repo / KEEP_FILE
    if not path.exists():
        return set()
    lines = (line.strip() for line in path.read_text().splitlines())
    return {line for line in lines if line and not line.startswith("#")}


def check(repo: Path, write: bool) -> list[str]:
    """The template paths `repo` differs on and does not keep; copied over when `write`."""
    keep = kept(repo)
    drift: list[str] = []
    for rel in template_files():
        if str(rel) in keep:
            continue
        source, target = TEMPLATE / rel, repo / rel
        if target.exists() and target.read_bytes() == source.read_bytes():
            continue
        drift.append(str(rel))
        if write:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    return drift


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repos", nargs="+", type=Path)
    parser.add_argument("--write", action="store_true", help="copy the template over what differs")
    args = parser.parse_args(argv)
    differs = False
    for repo in args.repos:
        drift = check(repo, args.write)
        verb = "updated" if args.write else "differs"
        for rel in drift:
            print(f"{repo.name}: {rel} {verb}")
        differs = differs or bool(drift)
    if not differs:
        print("every repo matches the template")
    return 1 if differs and not args.write else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
