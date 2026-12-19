"""Shared test configuration."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

#: Optional runtime dependencies that the test suite skips over when absent.
#: Tests guarding on these packages use ``pytest.importorskip`` or an explicit
#: ``pytest.skip`` with an install hint.
EXTRA_MODULES = ("h5py", "openpyxl", "pyarrow")

#: Source roots are discovered from the tree instead of being listed in the
#: root pyproject. Adding a plugin package must not require editing test config.
SOURCE_ROOTS = [
    ROOT / "packages" / "core" / "src",
    ROOT / "packages" / "cli" / "src",
    ROOT / "tools" / "fixtures-gen" / "src",
    *sorted((ROOT / "packages" / "formats").glob("*/*/src")),
    *sorted((ROOT / "packages" / "bundles").glob("*/src")),
]

for candidate in SOURCE_ROOTS:
    if candidate.exists():
        entry = str(candidate)
        if entry not in sys.path:
            sys.path.insert(0, entry)


@pytest.fixture(scope="session")
def registry():
    """A registry with the reference plugin installed."""
    import spectra_io_jcamp_dx
    from spectra_io import Registry

    reg = Registry()
    reg.register(spectra_io_jcamp_dx.plugin)
    return reg


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--require-extras",
        action="store_true",
        default=False,
        help=(
            "fail instead of skipping when an optional dependency is missing; "
            "the CI job that syncs the extras runs the suite with this flag"
        ),
    )


def pytest_configure(config: pytest.Config) -> None:
    """Turn a missing extra into a hard failure for the --require-extras job.

    Without this, a broken extras declaration looks exactly like a green run
    with a few more skips. With it, the numpy-only and the optional-dependency
    jobs report different things: the first one skips with an install hint, the
    second one fails loudly because the dependency it synced is not importable.
    """
    if not config.getoption("--require-extras"):
        return
    missing = [name for name in EXTRA_MODULES if importlib.util.find_spec(name) is None]
    if missing:
        raise pytest.UsageError(
            "--require-extras was passed but these optional dependencies are missing: "
            + ", ".join(missing)
            + ". Install them with `uv sync --all-packages --all-extras`."
        )
