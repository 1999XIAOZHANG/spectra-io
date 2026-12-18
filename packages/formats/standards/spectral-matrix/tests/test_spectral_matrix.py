"""Tests for the wide spectral matrix plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.spectral_matrix import build_spectral_matrix
from spectra_io import FormatError
from spectra_io_spectral_matrix import parse_spectral_matrix, plugin


def test_reads_a_matrix(tmp_path):
    path = tmp_path / "matrix.csv"
    path.write_text(build_spectral_matrix(n_points=16, n_samples=4), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 4
    assert dataset.x.unit == "nm"
    assert dataset.x.values[0] == 1100.0
    assert dataset.metadata["sample_id"] == [
        "sample_001",
        "sample_002",
        "sample_003",
        "sample_004",
    ]
    assert dataset.metadata["target.protein"][0] == 12.0


def test_the_matrix_is_recognised_by_content(tmp_path):
    path = tmp_path / "matrix.csv"
    path.write_text(build_spectral_matrix(n_points=12), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".csv")


def test_wavelengths_block_is_supported():
    text = (
        "Instrument export\n"
        "Wavelengths:\n"
        "1000,1004,1008,1012,1016,1020,1024,1028,1032,1036,1040,1044\n"
        "p0,p1,p2,p3,p4,p5,p6,p7,p8,p9,p10,p11\n"
        "0.1,0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9,1.0,1.1,1.2\n"
    )
    dataset = parse_spectral_matrix(text)
    assert dataset.n_points == 12
    assert dataset.n_series == 1
    assert dataset.x.values[0] == 1000.0


def test_a_missing_header_is_an_error(tmp_path):
    path = tmp_path / "broken.csv"
    path.write_text("just,some,labels\n1,2,3\n", encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
