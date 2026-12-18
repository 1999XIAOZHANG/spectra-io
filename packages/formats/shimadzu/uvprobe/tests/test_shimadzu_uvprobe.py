"""Tests for the Shimadzu UVProbe plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.shimadzu_uvprobe import build_uvprobe
from spectra_io_shimadzu_uvprobe import plugin


def test_reads_an_export(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_uvprobe(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.metadata["shimadzu.title"] == "Spectrum Data"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_uvprobe(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096])


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_uvprobe(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y[:, 0]))
    assert abs(dataset.x.values[peak] - 400.0) < 15.0
