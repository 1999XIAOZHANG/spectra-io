"""Tests for the VIAVI MicroNIR CSV plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.viavi_micronir_csv import build_viavi_micronir_csv
from spectra_io import FormatError
from spectra_io_viavi_micronir_csv import plugin


def test_reads_a_csv_matrix(tmp_path):
    path = tmp_path / "micronir.csv"
    path.write_text(build_viavi_micronir_csv(n_points=16, n_samples=4), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 4
    assert dataset.x.values[0] == 1100.0
    assert dataset.metadata["sample_id"][0] == "drug_001"
    assert dataset.metadata["viavi.variant"] == "csv-matrix"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "micronir.csv"
    path.write_text(build_viavi_micronir_csv(n_points=12), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".csv")


def test_no_numeric_headers_is_an_error(tmp_path):
    path = tmp_path / "micronir.csv"
    path.write_text("MicroNIR Pro CSV export\nSample,value\nx,1.0\n", encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
