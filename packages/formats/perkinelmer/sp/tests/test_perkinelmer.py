"""Tests for the PerkinElmer .sp plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.perkinelmer_sp import build_ascii_sp, build_binary_sp
from spectra_io_perkinelmer_sp import plugin


def test_reads_the_binary_variant(tmp_path):
    path = tmp_path / "synthetic.sp"
    path.write_bytes(build_binary_sp(n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.x.is_increasing()
    assert dataset.x.unit == "cm-1"
    assert dataset.metadata["pe.file_type"] == "Spectrum"


def test_descending_axis_is_normalised(tmp_path):
    path = tmp_path / "synthetic.sp"
    path.write_bytes(build_binary_sp(n_points=32, first=4000.0, last=700.0))

    dataset = plugin.reader(path)
    assert dataset.x.values[0] == 700.0
    assert dataset.x.values[-1] == 4000.0
    assert dataset.metadata["x.reversed"] is True


def test_reads_the_ascii_variant(tmp_path):
    path = tmp_path / "synthetic.sp"
    path.write_bytes(build_ascii_sp(n_points=32))

    dataset = plugin.reader(path)

    assert dataset.n_points == 32
    assert dataset.metadata["pe.variant"] == "ASCII (PEDS)"
    assert dataset.metadata["file.original_name"] == "synthetic.sp"


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.sp"
    path.write_bytes(build_binary_sp(n_points=256))

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 1600.0) < 60.0
