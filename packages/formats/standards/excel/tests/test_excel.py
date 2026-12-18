"""Tests for the Excel XLSX plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.excel import build_xlsx

pytest.importorskip("openpyxl")

from spectra_io_excel import read_excel  # noqa: E402


def test_xlsx_numeric_columns(tmp_path):
    path = tmp_path / "spectra.xlsx"
    path.write_bytes(build_xlsx(points=5))

    dataset = read_excel(path)

    assert dataset.n_points == 5
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.metadata["excel.sheet"] == "Spectra"
    assert dataset.metadata["excel.columns"] == ["sample", "background"]
