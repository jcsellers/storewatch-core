"""The release and template scripts."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import bump, sync_template


def test_bump_rewrites_only_the_pin() -> None:
    before = 'dependencies = [\n    "httpx>=0.28",\n    "storewatch-core @ https://x/v0.1.0.tar.gz",\n]\n'
    after = bump.bump(before, "0.2.0")
    assert '"httpx>=0.28"' in after
    assert "archive/refs/tags/v0.2.0.tar.gz" in after
    with pytest.raises(ValueError):
        bump.bump('dependencies = ["httpx"]', "0.2.0")


def test_bump_refuses_a_bad_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert bump.main(["latest", "."]) == 2


def test_sync_reports_drift_keeps_what_a_repo_keeps_and_writes(tmp_path: Path) -> None:
    files = sync_template.template_files()
    assert Path(".pre-commit-config.yaml") in files
    repo = tmp_path / "actor"
    repo.mkdir()
    (repo / ".template-keep").write_text("# own CI\n.github/workflows/ci.yml\n")
    drift = sync_template.check(repo, write=False)
    assert ".github/workflows/ci.yml" not in drift
    assert ".pre-commit-config.yaml" in drift
    assert sync_template.main([str(repo)]) == 1
    assert sync_template.main(["--write", str(repo)]) == 0
    assert sync_template.check(repo, write=False) == []
    assert not (repo / ".github/workflows/ci.yml").exists()
    assert sync_template.main([str(repo)]) == 0
