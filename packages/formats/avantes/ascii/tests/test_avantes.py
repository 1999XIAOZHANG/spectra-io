"""Tests for the Avantes AvaSoft ASCII plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.avantes_ascii import build_avantes, build_avantes_irr
from spectra_io_avantes_ascii import plugin


def test_reads_a_wave_table(tmp_path):
    path = tmp_path / "synthetic.trt"
    path.write_text(build_avantes(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 2
    assert dataset.x.values[0] == 400.0


def test_the_units_row_is_used(tmp_path):
    path = tmp_path / "synthetic.trt"
    path.write_text(build_avantes(n_points=8), encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.metadata["avantes.units"][0] == "nm"


def test_reads_a_two_column_trace(tmp_path):
    path = tmp_path / "synthetic.IRR"
    path.write_text(build_avantes_irr(n_points=8), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 1


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.trt"
    path.write_text(build_avantes(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y[:, 0]))
    assert abs(dataset.x.values[peak] - 500.0) < 20.0
