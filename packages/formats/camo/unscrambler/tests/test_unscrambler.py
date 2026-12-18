"""Tests for The Unscrambler CSV plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.unscrambler import build_unscrambler
from spectra_io import FormatError
from spectra_io_unscrambler import plugin


def test_reads_a_csv_export(tmp_path):
    path = tmp_path / "unscrambler.csv"
    path.write_text(build_unscrambler(n_points=16, n_samples=4), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 4
    assert dataset.metadata["unscrambler.variant"] == "csv-export"
    assert dataset.metadata["sample_id"][0] == "sample_001"
    assert dataset.metadata["title"] == "NIR calibration set"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "unscrambler.csv"
    path.write_text(build_unscrambler(n_points=12), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".csv")


def test_a_missing_spectral_axis_is_an_error(tmp_path):
    path = tmp_path / "unscrambler.csv"
    path.write_text("The Unscrambler export\nSample,protein\nx,12.0\n", encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
