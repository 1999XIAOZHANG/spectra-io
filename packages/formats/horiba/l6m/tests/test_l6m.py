"""Tests for the Horiba LabSpec 6 ``.l6m`` plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.horiba_l6m import build_l6m
from spectra_io import FormatError
from spectra_io_horiba_l6m import plugin, read_l6m


def test_map_is_decoded(tmp_path):
    path = tmp_path / "map.l6m"
    path.write_bytes(build_l6m(points=12, spectra=4, x_points=2, y_points=2))

    dataset = read_l6m(path)

    assert dataset.n_points == 12
    assert dataset.n_series == 4
    assert dataset.x.is_increasing()
    assert dataset.x.unit == "cm-1"
    assert dataset.primary.name == "intensity"
    assert dataset.metadata["horiba_l6m.spectrum_count"] == 4
    assert dataset.metadata["horiba_l6m.spatial_x"] == [0.0, 0.5]
    assert dataset.metadata["horiba_l6m.spatial_y"] == [10.0, 10.5]
    assert dataset.metadata["horiba_l6m.spatial_axis_order"] == "x_slowest_y_fastest"
    assert dataset.metadata["horiba_l6m.warnings"] == ["horiba_labspec6_binary_experimental"]


def test_single_spectrum_map_is_one_dimensional(tmp_path):
    path = tmp_path / "single.l6m"
    path.write_bytes(build_l6m(points=10, spectra=1, x_points=1, y_points=1))

    dataset = read_l6m(path)

    assert dataset.n_points == 10
    assert dataset.n_series == 1
    assert dataset.y.ndim == 1


def test_detector_uses_the_container_signature(tmp_path):
    assert plugin.detector is not None
    assert plugin.detector(build_l6m(), ".l6m")
    assert not plugin.detector(build_l6m(), ".txt")
    assert not plugin.detector(b"RaySpec6" + b"\x00" * 64, ".l6m")


def test_missing_axis_raises(tmp_path):
    data = build_l6m(points=10, spectra=1, x_points=1, y_points=1)
    marker = b"typm\x01\x00\x00\x00Spectr"
    broken = data.replace(marker, b"typm\x01\x00\x00\x00Xpectr")
    path = tmp_path / "broken.l6m"
    path.write_bytes(broken)

    with pytest.raises(FormatError):
        read_l6m(path)


def test_values_are_float64(tmp_path):
    path = tmp_path / "map.l6m"
    path.write_bytes(build_l6m())

    dataset = read_l6m(path)

    assert dataset.y.dtype == np.float64
