"""Tests for the Renishaw WDF plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.renishaw_wdf import build_wdf
from spectra_io_renishaw_wdf import plugin


def test_reads_a_single_spectrum(tmp_path):
    path = tmp_path / "synthetic.wdf"
    path.write_bytes(build_wdf(n_spectra=1, n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.n_series == 1
    assert dataset.x.unit == "cm-1"
    assert dataset.x.values[0] == 100.0
    assert dataset.x.values[-1] == 1800.0


def test_reads_several_spectra(tmp_path):
    path = tmp_path / "synthetic.wdf"
    path.write_bytes(build_wdf(n_spectra=3, n_points=32))

    dataset = plugin.reader(path)

    assert dataset.n_series == 3
    assert dataset.y.shape == (32, 3)
    assert dataset.z is not None


def test_container_metadata_is_collected(tmp_path):
    path = tmp_path / "synthetic.wdf"
    path.write_bytes(build_wdf(n_spectra=1, n_points=16))

    dataset = plugin.reader(path)
    assert dataset.metadata["wdf.point_count"] == 16
    assert dataset.metadata["wdf.spectrum_count"] == 1
    assert dataset.metadata["title"] == "synthetic wdf fixture"
    assert dataset.metadata["acq.application"] == "WiRE"


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.wdf"
    path.write_bytes(build_wdf(n_spectra=1, n_points=256))

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 1000.0) < 30.0


def test_the_magic_is_recognised(tmp_path):
    path = tmp_path / "synthetic.wdf"
    path.write_bytes(build_wdf(n_spectra=1, n_points=8))
    assert plugin.matches_magic(path.read_bytes()[:64])
