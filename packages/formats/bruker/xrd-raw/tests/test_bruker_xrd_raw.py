"""Tests for the Bruker AXS RAW v4 plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.bruker_xrd_raw import (
    build_bruker_raw,
    build_raw_version,
    generate_bruker_xrd_raw,
    intensity,
)
from spectra_io import FormatError, Registry
from spectra_io_bruker_xrd_raw import plugin


def _write(tmp_path, data: bytes, name: str = "sample.raw"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _expected_counts(start: float, step: float, points: int) -> np.ndarray:
    axis = start + step * np.arange(points, dtype=np.float64)
    return np.asarray([np.float32(intensity(value)) for value in axis], dtype=np.float64)


def test_reads_a_synthetic_raw4_scan(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_bruker_raw()))

    assert dataset.n_points == 1501
    assert dataset.n_series == 1
    assert dataset.x.unit == "deg"
    assert dataset.x.label == "2Theta"
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == 10.0
    assert dataset.x.values[-1] == pytest.approx(40.0)
    assert dataset.y.dtype == np.float64


def test_the_counts_are_the_float32_values_in_the_data_records(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_bruker_raw(points=201)))

    assert np.array_equal(dataset.y, _expected_counts(10.0, 0.02, 201))


def test_the_header_metadata_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_bruker_raw()))

    assert dataset.metadata["bruker.raw_version"] == 4
    assert dataset.metadata["bruker.anode"] == "Cu"
    assert dataset.metadata["bruker.wavelengths_angstrom"]["kalpha1"] == 1.540598
    assert dataset.metadata["bruker.wavelengths_angstrom"]["kbeta"] == 1.392250
    assert dataset.metadata["bruker.scan_axis"] == "2Theta"
    assert dataset.metadata["bruker.scan_type"] == "Locked Coupled"
    assert dataset.metadata["bruker.start_angle"] == 10.0
    assert dataset.metadata["bruker.step_size"] == 0.02
    assert dataset.metadata["bruker.end_angle"] == pytest.approx(40.0)
    assert dataset.metadata["bruker.step_count"] == 1501
    assert dataset.metadata["bruker.step_time_s"] == pytest.approx(0.5)
    assert dataset.metadata["bruker.keys"]["SAMPLEID"] == "SYNTHETIC-RAW"
    assert dataset.metadata["bruker.date"] == "20260101"
    assert dataset.metadata["y.unit"] == "counts"


def test_provenance_names_the_format_and_the_version(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_bruker_raw(points=51)))

    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "bruker-xrd-raw"
    assert dataset.provenance.spec_revision == "RAW4.00"
    assert dataset.provenance.producer == "spectra-io fixtures-gen"


def test_the_fixture_places_the_anode_at_the_reference_offset():
    # 0x01A8 is the fixed anode position given in the published RAW v4 layout;
    # the fixture reproduces it so the fact is covered rather than only documented.
    assert build_bruker_raw()[0x01A8:0x01AC] == b"Cu\x00\x00"


def test_a_descending_scan_is_reversed_to_an_ascending_axis(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_bruker_raw(points=501, start=70.0, step=-0.02)))

    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(60.0)
    assert dataset.x.values[-1] == pytest.approx(70.0)
    assert dataset.metadata["x.reversed"] is True
    assert np.array_equal(dataset.y, _expected_counts(70.0, -0.02, 501)[::-1])


def test_the_stride_comes_from_the_header_not_from_an_eight_byte_assumption(tmp_path):
    wide = plugin.reader(_write(tmp_path, build_bruker_raw(points=101, datum_size=8)))
    narrow = plugin.reader(_write(tmp_path, build_bruker_raw(points=101, datum_size=4)))

    assert np.array_equal(wide.y, narrow.y)
    assert wide.metadata["bruker.ranges"][0]["datum_size"] == 8
    assert narrow.metadata["bruker.ranges"][0]["datum_size"] == 4


def test_two_ranges_become_two_signals(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_bruker_raw(points=201, ranges=2)))

    assert len(dataset.signals) == 2
    assert [signal.name for signal in dataset.signals] == ["range 1", "range 2"]
    assert dataset.signals[0].n_points == 201
    assert dataset.signals[1].n_points == 100
    assert dataset.signals[1].x.values[0] == 40.0
    assert dataset.metadata["bruker.ranges"][1]["start"] == 40.0


def test_an_unknown_scan_type_is_assumed_to_be_two_theta(tmp_path):
    data = build_bruker_raw(points=51, scan_type="Mystery Coupled", flag_scanned=False)
    dataset = plugin.reader(_write(tmp_path, data))

    assert dataset.metadata["bruker.axis_assumed"] is True
    assert dataset.metadata["bruker.ranges"][0]["axis_assumed"] is True


def test_a_recognised_non_two_theta_scan_is_refused(tmp_path):
    data = build_bruker_raw(points=51, scan_type="Rocking Curve", flag_scanned=False)

    with pytest.raises(FormatError, match="not a theta-2theta profile"):
        plugin.reader(_write(tmp_path, data))


def test_a_non_two_theta_drive_is_refused(tmp_path):
    data = build_bruker_raw(points=51, scan_drive="Chi")

    with pytest.raises(FormatError, match="not 2theta"):
        plugin.reader(_write(tmp_path, data))


@pytest.mark.parametrize(
    ("magic", "snippet"),
    [
        (b"RAW ", "version 1"),
        (b"RAW2", "version 2"),
        (b"RAW1.01", "version 3"),
    ],
    ids=["v1", "v2", "v3"],
)
def test_the_older_versions_are_refused_by_name(tmp_path, magic, snippet):
    with pytest.raises(FormatError) as info:
        plugin.reader(_write(tmp_path, build_raw_version(magic)))

    assert snippet in str(info.value)
    assert info.value.format_name == "bruker-xrd-raw"


def test_a_file_that_is_not_bruker_raw_is_refused(tmp_path):
    with pytest.raises(FormatError, match="not a Bruker RAW"):
        plugin.reader(_write(tmp_path, b"PK\x03\x04" + b"\x00" * 200))


def test_a_truncated_data_block_is_refused(tmp_path):
    data = build_bruker_raw(points=101)[:-40]

    with pytest.raises(FormatError, match="truncated"):
        plugin.reader(_write(tmp_path, data))


def test_a_truncated_preamble_is_refused(tmp_path):
    with pytest.raises(FormatError, match="shorter than"):
        plugin.reader(_write(tmp_path, b"RAW4.00\x00" + b"\x00" * 10))


def test_a_raw4_file_without_a_range_is_refused(tmp_path):
    with pytest.raises(FormatError, match="no measurement range"):
        plugin.reader(_write(tmp_path, b"RAW4.00\x00".ljust(61, b"\x00")))


def test_the_magic_is_detected_without_the_extension(tmp_path):
    registry = Registry([plugin])
    path = _write(tmp_path, build_bruker_raw(points=16), name="mystery.bin")

    assert registry.detect(path).name == "bruker-xrd-raw"


def test_the_generator_is_deterministic(tmp_path):
    first = tmp_path / "first.raw"
    second = tmp_path / "second.raw"
    generate_bruker_xrd_raw(first)
    generate_bruker_xrd_raw(second)

    assert first.read_bytes() == second.read_bytes()
    assert plugin.reader(first).n_points == 1501
