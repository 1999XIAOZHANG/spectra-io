"""Shared test configuration."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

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
