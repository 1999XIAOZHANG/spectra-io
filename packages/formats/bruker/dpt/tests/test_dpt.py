"""Tests for the Bruker OPUS .dpt plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.bruker_dpt import build_dpt
from spectra_io_bruker_dpt import plugin


def test_reads_an_export(tmp_path):
    path = tmp_path / "synthetic.dpt"
    path.write_text(build_dpt(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.x.unit == "cm-1"
    assert dataset.x.values[0] == 400.0


def test_comma_separated_rows_are_accepted(tmp_path):
    path = tmp_path / "synthetic.dpt"
    path.write_text("400,0.1\n500,0.2\n600,0.3\n", encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.n_points == 3


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.dpt"
    path.write_text(build_dpt(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096])


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.dpt"
    path.write_text(build_dpt(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 1650.0) < 120.0
