"""Tests for the axis-first spectral table plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.spectral_table import build_table
from spectra_io_spectral_table import plugin


def test_reads_a_table(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text(build_table(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.x.values[0] == 740.0


def test_metadata_preamble_is_kept(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text(build_table(n_points=8), encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.metadata["first_column"] == "X"
    assert dataset.metadata["x_units"] == "nm"


def test_descending_axis_is_normalised(tmp_path):
    text = "Wavelength_nm,absorbance\n800,0.1\n700,0.2\n600,0.3\n"
    path = tmp_path / "table.csv"
    path.write_text(text, encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.x.values[0] == 600.0
    assert dataset.x.values[-1] == 800.0
    assert dataset.metadata["x.reversed"] is True


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text(build_table(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y[:, 0]))
    assert abs(dataset.x.values[peak] - 900.0) < 30.0
