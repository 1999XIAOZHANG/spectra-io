"""Tests for the NumPy .npy plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.npy import build_npy
from spectra_io_npy import plugin


def test_reads_a_one_dimensional_array(tmp_path):
    path = tmp_path / "array.npy"
    path.write_bytes(build_npy(n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.n_series == 1
    assert dataset.metadata["npy.descr"] == "<f8"


def test_round_trip(tmp_path):
    from spectra_io import Dataset

    original = np.arange(16, dtype=np.float64).reshape(4, 4)
    dataset = Dataset.from_arrays(np.arange(4, dtype=np.float64), original)
    path = tmp_path / "out.npy"
    plugin.writer(path, dataset)
    back = plugin.reader(path)

    assert np.allclose(back.y, dataset.to_2d())


def test_magic_is_recognised(tmp_path):
    path = tmp_path / "array.npy"
    path.write_bytes(build_npy(n_points=8))
    assert plugin.matches_magic(path.read_bytes()[:64])
