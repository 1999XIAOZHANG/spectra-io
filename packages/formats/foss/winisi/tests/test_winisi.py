"""Tests for the FOSS WinISI plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.foss_winisi import build_winisi
from spectra_io import FormatError
from spectra_io_foss_winisi import plugin, read_winisi


def test_calibration_file_exposes_targets(tmp_path):
    path = tmp_path / "sample.cal"
    path.write_bytes(build_winisi(file_type=2, samples=3, points=6, constituents=2))

    dataset = read_winisi(path)

    assert dataset.n_points == 6
    assert dataset.n_series == 3
    assert dataset.x.is_increasing()
    assert np.allclose(dataset.x.values, np.arange(1000.0, 1011.0, 2.0))
    assert dataset.metadata["foss_winisi.file_kind"] == "calibration"
    assert dataset.metadata["foss_winisi.constituents"] == ["moisture", "protein"]
    targets = dataset.metadata["foss_winisi.targets"]
    assert targets[0] == {"moisture": 12.5, "protein": 38.0}
    assert dataset.metadata["y.unit"] == "AU"


def test_spectra_only_file_has_no_targets(tmp_path):
    path = tmp_path / "sample.nir"
    path.write_bytes(build_winisi(file_type=1, constituents=0, samples=2))

    dataset = read_winisi(path)

    assert dataset.n_series == 2
    assert dataset.metadata["foss_winisi.constituents"] == []
    assert dataset.metadata["foss_winisi.targets"] == [{}, {}]


def test_deleted_blocks_are_skipped(tmp_path):
    path = tmp_path / "sample.nir"
    path.write_bytes(build_winisi(file_type=1, constituents=0, samples=2, deleted=1))

    dataset = read_winisi(path)

    assert dataset.n_series == 2
    assert dataset.metadata["foss_winisi.skipped_deleted_blocks"] == 1


def test_multi_segment_axis_is_rebuilt(tmp_path):
    path = tmp_path / "sample.nir"
    path.write_bytes(build_winisi(file_type=1, constituents=0, points=6))

    dataset = read_winisi(path)
    assert dataset.metadata["foss_winisi.segments"] == 1
    assert dataset.metadata["foss_winisi.segment_steps"][0] == pytest.approx(2.0)


def test_detector_requires_a_winisi_header(tmp_path):
    assert plugin.detector is not None
    assert plugin.detector(build_winisi(file_type=1), ".nir")
    assert not plugin.detector(b"NIRCAL Project File\n" + b"\x00" * 900, ".nir")
    assert not plugin.detector(b"\x00" * 64, ".cal")


def test_truncated_file_raises(tmp_path):
    path = tmp_path / "broken.cal"
    path.write_bytes(build_winisi(file_type=2)[:0x200])

    with pytest.raises(FormatError):
        read_winisi(path)
