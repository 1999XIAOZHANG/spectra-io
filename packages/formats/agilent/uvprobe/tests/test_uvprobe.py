"""Tests for the Agilent UV-Probe plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.agilent_uvprobe import build_kin
from spectra_io_agilent_uvprobe import plugin


def test_reads_a_single_dataset(tmp_path):
    path = tmp_path / "synthetic.kin"
    path.write_bytes(build_kin(n_datasets=1, n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.n_series == 1
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.metadata["uvprobe.measuring_mode"] == "absorbance"


def test_reads_several_datasets(tmp_path):
    path = tmp_path / "synthetic.kin"
    path.write_bytes(build_kin(n_datasets=3, n_points=32))

    dataset = plugin.reader(path)

    assert dataset.n_series == 3
    assert dataset.y.shape == (32, 3)
    assert dataset.metadata["uvprobe.dataset_count"] == 3


def test_measuring_mode_is_reported(tmp_path):
    path = tmp_path / "synthetic.kin"
    path.write_bytes(build_kin(n_datasets=1, n_points=16, mode=1))

    dataset = plugin.reader(path)
    assert dataset.metadata["uvprobe.measuring_mode"] == "transmittance"
    assert dataset.metadata["y.unit"] == "%"


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.kin"
    path.write_bytes(build_kin(n_datasets=1, n_points=128))

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 400.0) < 20.0
