"""Tests for the FOSS NSAS DA plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.foss_nsas_da import build_cn, build_da
from spectra_io import FormatError
from spectra_io_foss_nsas_da import plugin, read_nsas_da


def test_da_records_with_cn_targets(tmp_path):
    path = tmp_path / "beer.da"
    path.write_bytes(build_da(points=700, samples=2, constituents=2))
    path.with_suffix(".CN").write_bytes(build_cn(rows=2, constituents=2))

    dataset = read_nsas_da(path)

    assert dataset.n_points == 700
    assert dataset.n_series == 2
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(1100.0)
    assert dataset.x.values[-1] == pytest.approx(2498.0)
    assert dataset.metadata["foss_nsas_da.geometry"] == "1100-2500/700"
    assert dataset.metadata["foss_nsas_da.sample_ids"] == ["BEER001", "BEER002"]
    assert dataset.metadata["foss_nsas_da.constituent_names"] == ["water", "oil"]
    targets = dataset.metadata["foss_nsas_da.targets"]
    assert targets[0] == {"water": 1.5, "oil": 1.75}
    assert dataset.metadata["foss_nsas_da.timestamps"][0] == "2026-11-12 09:30:15"


def test_missing_cn_is_reported(tmp_path):
    path = tmp_path / "beer.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))

    dataset = read_nsas_da(path)

    assert dataset.metadata["foss_nsas_da.missing_reference_file"] is True
    assert "foss_nsas_da.targets" not in dataset.metadata


def test_cn_row_count_mismatch_is_reported(tmp_path):
    path = tmp_path / "beer.da"
    path.write_bytes(build_da(points=700, samples=2, constituents=2))
    path.with_suffix(".CN").write_bytes(build_cn(rows=3, constituents=2))

    dataset = read_nsas_da(path)

    assert "rows for 2 .DA records" in dataset.metadata["foss_nsas_da.reference_error"]


def test_detector_is_geometry_driven(tmp_path):
    assert plugin.detector is not None
    assert plugin.detector(build_da(points=700), ".da")
    assert not plugin.detector(build_da(points=700)[:64], ".da")
    broken = bytearray(build_da(points=700))
    broken[0x10:0x12] = (999).to_bytes(2, "little")
    assert not plugin.detector(bytes(broken), ".da")


def test_unaligned_file_raises(tmp_path):
    path = tmp_path / "broken.da"
    path.write_bytes(build_da(points=700, samples=1) + b"\x00")

    with pytest.raises(FormatError):
        read_nsas_da(path)


def test_non_finite_spectrum_is_rejected(tmp_path):
    data = bytearray(build_da(points=700, samples=1))
    data[0x80:0x84] = b"\x00\x00\xc0\x7f"
    path = tmp_path / "nan.da"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError):
        read_nsas_da(path)


def test_second_observed_geometry_is_accepted(tmp_path):
    path = tmp_path / "large.da"
    path.write_bytes(build_da(points=1050, samples=1))

    dataset = read_nsas_da(path)

    assert dataset.n_points == 1050
    assert np.allclose(np.diff(dataset.x.values), 2.0)
