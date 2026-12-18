.PHONY: help install test lint fmt matrix clean

help:
	@echo "install    uv sync --all-packages"
	@echo "test       uv run pytest"
	@echo "lint       uv run ruff check . && uv run ruff format --check ."
	@echo "fmt        uv run ruff check --fix . && uv run ruff format ."
	@echo "matrix     uv run python tools/support-matrix/generate.py"

install:
	uv sync --all-packages

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .

fmt:
	uv run ruff check --fix .
	uv run ruff format .

matrix:
	uv run python tools/support-matrix/generate.py

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache build dist