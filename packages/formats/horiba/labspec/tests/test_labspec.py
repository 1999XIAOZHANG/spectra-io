"""Tests for the Horiba LabSpec plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.horiba_labspec import build_labspec, build_labspec_series
from spectra_io_horiba_labspec import plugin


def test_reads_a_two_column_export(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.x.unit == "cm-1"
    assert dataset.metadata["labspec.layout"] == "two_column"


def test_reads_a_series_row_export(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec_series(n_points=8, n_spectra=3), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_series == 3
    assert dataset.y.shape == (8, 3)
    assert dataset.metadata["labspec.layout"] == "series_rows"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096])


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 320.0) < 8.0
