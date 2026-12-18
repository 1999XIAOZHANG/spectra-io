"""Cross-check the Excel reader against openpyxl.

openpyxl is both the reader's optional runtime dependency and an independent
way to inspect the same cells. The oracle returns the raw grid; the test
applies the reader's documented header rule itself.
"""

from __future__ import annotations

import importlib.util

import pytest
from fixtures_gen.excel import build_xlsx
from helpers import assert_close
from spectra_io_excel import read_excel

pytestmark = [
    pytest.mark.oracle,
    pytest.mark.skipif(
        importlib.util.find_spec("openpyxl") is None,
        reason="the Excel reader needs the openpyxl extra; install spectra-io-excel[xlsx]",
    ),
]


def test_xlsx_matches_openpyxl(oracle, tmp_path):
    path = tmp_path / "spectra.xlsx"
    path.write_bytes(build_xlsx(points=5))

    payload = oracle.probe("openpyxl", "excel_openpyxl.py", path)
    assert payload["ok"], payload.get("error")
    rows = payload["rows"]
    header, data = rows[0], rows[1:]
    assert header == ["wavelength", "sample", "background"]

    dataset = read_excel(path)
    assert payload["sheet"] == dataset.metadata["excel.sheet"]
    assert dataset.metadata["excel.columns"] == header[1:]
    assert_close("axis", dataset.x.values, [row[0] for row in data])
    assert_close("series", dataset.y, [[row[1], row[2]] for row in data])
