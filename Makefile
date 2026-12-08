.PHONY: install verify test

install:
	uv sync --frozen

# Every gate CI runs, in CI's order. The library is held to a higher coverage
# floor than the actors: every actor inherits its bugs.
verify:
	uv run pre-commit run --all-files --show-diff-on-failure
	uv run ruff check .
	uv run ruff format --check .
	uv run pyright
	uv run pytest --cov --cov-fail-under=100

test:
	uv run pytest
