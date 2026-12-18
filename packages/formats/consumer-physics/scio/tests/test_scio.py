"""Tests for the Consumer Physics SCiO plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.scio import build_scio
from spectra_io_scio import plugin


def test_reads_a_band_export(tmp_path):
    path = tmp_path / "synthetic.csv"
    path.write_text(build_scio(n_rows=3), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_series == 3
    assert dataset.y.shape[0] == 33
    assert dataset.metadata["scio.layout"] == "band"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.csv"
    path.write_text(build_scio(n_rows=2), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096])


def test_a_plain_csv_is_not_claimed(tmp_path):
    path = tmp_path / "plain.csv"
    path.write_text("x,y\n1,2\n", encoding="utf-8")
    assert not plugin.detector(path.read_bytes()[:4096])


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.csv"
    path.write_text(build_scio(n_rows=1), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y[:, 0]))
    assert 850 <= dataset.x.values[peak] <= 950
