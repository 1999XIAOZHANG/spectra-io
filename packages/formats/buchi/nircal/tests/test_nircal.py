"""Tests for the BUCHI NIRCal plugin."""

from __future__ import annotations

from fixtures_gen.buchi_nircal import build_nircal
from spectra_io_buchi_nircal import read_nircal


def test_nircal_spectra_and_wavenumbers(tmp_path):
    path = tmp_path / "sample.nir"
    path.write_bytes(build_nircal(points=8, spectra=2))

    dataset = read_nircal(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "cm-1"
    assert dataset.x.values[0] < dataset.x.values[-1]
    assert dataset.metadata["nircal.n_spectra"] == 2
    assert dataset.metadata["nircal.wavenumber_source"] == "text"


def test_nircal_without_text_axis_falls_back_to_index(tmp_path):
    path = tmp_path / "index.nir"
    path.write_bytes(build_nircal(points=4, spectra=1).replace(b"4 Values\n", b""))

    dataset = read_nircal(path)

    assert dataset.metadata["nircal.wavenumber_source"] == "index"
    assert dataset.x.values.tolist() == [0.0, 1.0, 2.0, 3.0]
