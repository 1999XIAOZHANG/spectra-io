"""Tests for the FOSS NSAS DA plugin."""

from __future__ import annotations

import struct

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


@pytest.mark.parametrize("points", [700, 1050, 1700, 4200])
def test_every_supported_geometry_is_accepted(tmp_path, points):
    path = tmp_path / f"geometry-{points}.da"
    path.write_bytes(build_da(points=points, samples=1))

    dataset = read_nsas_da(path)

    assert dataset.n_points == points
    assert dataset.metadata["foss_nsas_da.geometry_supported"] is True
    assert dataset.metadata["foss_nsas_da.supported_point_counts"] == [700, 1050, 1700, 4200]


def test_vision_geometry_is_named_and_rejected(tmp_path):
    data = bytearray(build_da(points=700, samples=1))
    data[0x0E:0x10] = (3101).to_bytes(2, "little")
    path = tmp_path / "vision.da"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError, match="Vision"):
        read_nsas_da(path)


def test_geometry_outside_the_table_is_rejected(tmp_path):
    data = bytearray(build_da(points=700, samples=1))
    data[0x0E:0x10] = (999).to_bytes(2, "little")
    path = tmp_path / "unknown.da"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError, match="supported point counts"):
        read_nsas_da(path)


def test_wavelength_bounds_must_match_the_point_count(tmp_path):
    data = bytearray(build_da(points=700, samples=1))
    data[0x10:0x12] = (1110).to_bytes(2, "little")
    path = tmp_path / "bounds.da"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError, match="wavelength bounds"):
        read_nsas_da(path)


def test_more_than_32_constituents_is_rejected(tmp_path):
    data = bytearray(build_da(points=700, samples=1))
    data[0x1E:0x20] = (33).to_bytes(2, "little")
    path = tmp_path / "too-many.da"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError, match="33 constituents"):
        read_nsas_da(path)


def test_maximum_constituent_count_uses_every_slot(tmp_path):
    names = tuple(f"C{slot:02d}" for slot in range(32))
    path = tmp_path / "full.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=32))
    path.with_suffix(".cn").write_bytes(
        build_cn(rows=1, constituents=32, names=names)
    )

    dataset = read_nsas_da(path)

    assert dataset.metadata["foss_nsas_da.reference_slots"] == 32
    assert dataset.metadata["foss_nsas_da.reference_rows"] == 1
    assert len(dataset.metadata["foss_nsas_da.constituent_names"]) == 32
    assert len(dataset.metadata["foss_nsas_da.targets"][0]) == 32


def test_zero_reference_value_is_not_missing(tmp_path):
    path = tmp_path / "zero.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))
    cn = bytearray(build_cn(rows=1, constituents=2))
    cn[384:388] = struct.pack("<f", 0.0)
    path.with_suffix(".CN").write_bytes(bytes(cn))

    dataset = read_nsas_da(path)

    assert dataset.metadata["foss_nsas_da.targets"][0]["water"] == 0.0


def test_inactive_cn_slots_are_ignored(tmp_path):
    path = tmp_path / "padding.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))
    path.with_suffix(".CN").write_bytes(
        build_cn(rows=1, constituents=2, padding=float("nan"))
    )

    dataset = read_nsas_da(path)

    assert dataset.metadata["foss_nsas_da.targets"][0] == {"water": 1.5, "oil": 1.75}


def test_non_finite_active_reference_value_is_reported(tmp_path):
    path = tmp_path / "bad-cn.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))
    cn = bytearray(build_cn(rows=1, constituents=2))
    cn[384:388] = b"\x00\x00\xc0\x7f"
    path.with_suffix(".CN").write_bytes(bytes(cn))

    dataset = read_nsas_da(path)

    assert "non-finite" in dataset.metadata["foss_nsas_da.reference_error"]
    assert "foss_nsas_da.targets" not in dataset.metadata


def test_missing_names_fall_back_to_slot_keys(tmp_path):
    path = tmp_path / "nameless.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))
    path.with_suffix(".CN").write_bytes(build_cn(rows=1, constituents=2, names=()))

    dataset = read_nsas_da(path)

    assert dataset.metadata["foss_nsas_da.constituent_names"] == [
        "constituent_1",
        "constituent_2",
    ]


def test_no_constituents_ignores_the_companion(tmp_path):
    path = tmp_path / "plain.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=0))
    path.with_suffix(".CN").write_bytes(build_cn(rows=1, constituents=2))

    dataset = read_nsas_da(path)

    assert "foss_nsas_da.targets" not in dataset.metadata
    assert dataset.metadata["foss_nsas_da.reference_file_ignored"]


def test_short_cn_header_is_reported(tmp_path):
    path = tmp_path / "short.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))
    path.with_suffix(".CN").write_bytes(b"X" * 100)

    dataset = read_nsas_da(path)

    assert "shorter than its header" in dataset.metadata["foss_nsas_da.reference_error"]


def test_misaligned_cn_rows_are_reported(tmp_path):
    path = tmp_path / "aligned.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))
    path.with_suffix(".CN").write_bytes(build_cn(rows=1, constituents=2) + b"\x00")

    dataset = read_nsas_da(path)

    assert "not aligned" in dataset.metadata["foss_nsas_da.reference_error"]


def test_a_record_with_a_different_constituent_count_is_rejected(tmp_path):
    data = bytearray(build_da(points=700, samples=2, constituents=2))
    stride = len(data) // 2
    data[stride + 0x1E : stride + 0x20] = (1).to_bytes(2, "little")
    path = tmp_path / "mixed.da"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError, match="different constituent count"):
        read_nsas_da(path)


def test_a_record_with_a_different_point_count_is_rejected(tmp_path):
    data = bytearray(build_da(points=700, samples=2))
    stride = len(data) // 2
    data[stride + 0x0E : stride + 0x10] = (1050).to_bytes(2, "little")
    data[stride + 0x10 : stride + 0x12] = (400).to_bytes(2, "little")
    data[stride + 0x12 : stride + 0x14] = (2500).to_bytes(2, "little")
    path = tmp_path / "mixed-points.da"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError, match="record 1 holds"):
        read_nsas_da(path)
