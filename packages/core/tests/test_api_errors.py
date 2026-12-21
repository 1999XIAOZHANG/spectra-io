"""A path that cannot be read is a library error, not a traceback."""

from __future__ import annotations

from pathlib import Path

import pytest
from spectra_io import SpectraIOError, read_dataset


def test_missing_file_raises_spectra_io_error(tmp_path: Path) -> None:
    with pytest.raises(SpectraIOError, match="cannot read"):
        read_dataset(tmp_path / "missing.csv")


def test_directory_without_a_plugin_raises_spectra_io_error(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "notes.txt").write_text("nothing to sniff", encoding="utf-8")

    with pytest.raises(SpectraIOError):
        read_dataset(plain)
