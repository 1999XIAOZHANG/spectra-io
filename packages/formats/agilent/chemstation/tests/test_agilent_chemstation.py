"""Tests for the Agilent ChemStation ``.ch`` / ``.uv`` / ``.D`` reader."""

from __future__ import annotations

import os
import struct
from pathlib import Path

import numpy as np
import pytest
from fixtures_gen.agilent_chemstation import (
    SAMPLE_UV_TIMES_MS,
    build_ch_fid_179,
    build_ch_uv_130,
    build_chemstation_directory,
    build_uv_131,
    fid_values,
    segmented_values,
    uv_times_minutes,
    uv_values,
    uv_wavelengths,
)
from spectra_io import FormatError, Metadata, Registry, read_dataset
from spectra_io_agilent_chemstation import (
    detect_chemstation_directory,
    detect_chemstation_file,
    plugin,
)

HEADER = 0x1800
UV_HEADER = 0x1000


def _write(tmp_path, name, payload):
    path = tmp_path / name
    path.write_bytes(payload)
    return path


def _put_string(raw: bytearray, offset: int, text: str) -> None:
    encoded = text.encode("utf-16-le")
    raw[offset] = len(encoded) // 2
    raw[offset + 1 : offset + 1 + len(encoded)] = encoded


def _header_with_type(type_no: str) -> bytearray:
    raw = bytearray(HEADER + 8)
    _put_string(raw, 0x146, type_no)
    _put_string(raw, 0x15B, "LC DATA FILE")
    return raw


# --------------------------------------------------------------------------- #
# .ch type 179 / 181 (little-endian float64)
# --------------------------------------------------------------------------- #


def test_reads_a_179_fid(tmp_path):
    path = _write(tmp_path, "FID1A.ch", build_ch_fid_179(scaling=2.0))

    dataset = read_dataset(path, registry=Registry([plugin]))

    assert dataset.n_points == 16
    assert dataset.primary.dims == ("x",)
    assert dataset.x.unit == "min"
    assert dataset.x.label == "retention time"
    assert dataset.x.values[0] == pytest.approx(0.0)
    assert dataset.x.values[-1] == pytest.approx(15.0)
    assert np.allclose(dataset.y, fid_values(16) * 2.0)

    vendor = dataset.metadata["vendor"]
    assert vendor["type"] == 179
    assert vendor["units"] == "pA"
    assert vendor["signal"] == "FID1A"
    assert vendor["count"] == 16
    assert vendor["scaling"] == pytest.approx(2.0)
    assert dataset.primary.name == "FID1A"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "agilent-chemstation"
    assert dataset.provenance.spec_revision == "ch-type-179"


def test_179_requires_a_finite_scaling(tmp_path):
    raw = bytearray(build_ch_fid_179())
    struct.pack_into(">d", raw, 0x127C, float("nan"))
    path = _write(tmp_path, "FID1A.ch", bytes(raw))

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert info.value.offset == 0x127C
    assert "scaling" in str(info.value)


def test_179_rejects_a_count_length_mismatch(tmp_path):
    path = _write(tmp_path, "FID1A.ch", build_ch_fid_179() + b"\x00" * 8)

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    message = str(info.value)
    assert "count is 16" in message
    assert "expected" in message
    assert "file has" in message


def test_179_rejects_a_truncated_header(tmp_path):
    path = _write(tmp_path, "FID1A.ch", build_ch_fid_179()[:0x1000])

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "truncated" in str(info.value)
    assert info.value.offset == 0


def test_179_degrades_a_flat_time_axis(tmp_path):
    path = _write(
        tmp_path,
        "FID1A.ch",
        build_ch_fid_179(first_ms=1000.0, last_ms=1000.0),
    )

    dataset = plugin.reader(path)

    assert np.array_equal(dataset.x.values, np.arange(16, dtype=np.float64))
    assert dataset.x.is_increasing()
    assert dataset.metadata["vendor"]["axis_degraded"] is True
    assert "time_axis_degraded" in dataset.provenance.notes


def test_reads_a_181_float64_channel(tmp_path):
    raw = bytearray(build_ch_fid_179())
    _put_string(raw, 0x146, "181")
    path = _write(tmp_path, "FID1B.ch", bytes(raw))

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.metadata["vendor"]["type"] == 181
    assert dataset.provenance.spec_revision == "ch-type-181"


def test_179_with_one_point_uses_a_zero_axis(tmp_path):
    path = _write(tmp_path, "FID1A.ch", build_ch_fid_179(count=1))

    dataset = plugin.reader(path)

    assert dataset.n_points == 1
    assert dataset.x.values.tolist() == [0.0]
    assert dataset.metadata["vendor"]["axis_degraded"] is True


# --------------------------------------------------------------------------- #
# .ch type 130 / 30 (big-endian segmented delta)
# --------------------------------------------------------------------------- #


def test_reads_a_130_segmented_channel(tmp_path):
    path = _write(tmp_path, "DAD1A.ch", build_ch_uv_130(scaling=0.5))

    dataset = read_dataset(path, registry=Registry([plugin]))

    assert dataset.n_points == 15
    assert np.allclose(dataset.y, np.asarray(segmented_values(), dtype=np.float64) * 0.5)
    assert dataset.x.values[0] == pytest.approx(0.0)
    assert dataset.x.values[-1] == pytest.approx(14.0)
    assert dataset.metadata["vendor"]["type"] == 130
    assert dataset.metadata["vendor"]["units"] == "mAU"
    assert dataset.primary.name == "DAD1A"


def test_reads_a_30_segmented_channel(tmp_path):
    raw = bytearray(build_ch_uv_130())
    _put_string(raw, 0x146, "30")
    path = _write(tmp_path, "CAD1A.ch", bytes(raw))

    dataset = plugin.reader(path)

    assert dataset.n_points == 15
    assert np.allclose(dataset.y, segmented_values())
    assert dataset.metadata["vendor"]["type"] == 30


def test_130_rejects_an_unexpected_segment_label(tmp_path):
    raw = bytearray(build_ch_uv_130())
    raw[HEADER] = 15
    path = _write(tmp_path, "DAD1A.ch", bytes(raw))

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert info.value.offset == HEADER
    assert "label" in str(info.value)


def test_130_requires_the_two_byte_terminator(tmp_path):
    path = _write(tmp_path, "DAD1A.ch", build_ch_uv_130()[:-2])

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "terminator" in str(info.value)


# --------------------------------------------------------------------------- #
# .uv type 131 (two-dimensional DAD spectra)
# --------------------------------------------------------------------------- #


def test_reads_a_131_uv_spectrum(tmp_path):
    path = _write(tmp_path, "DAD1.uv", build_uv_131())

    dataset = read_dataset(path, registry=Registry([plugin]))

    signal = dataset.primary
    assert signal.dims == ("x", "series")
    assert signal.shape == (106, 3)
    assert signal.coords["x"].unit == "nm"
    assert signal.coords["x"].label == "wavelength"
    assert signal.coords["series"].unit == "min"
    assert signal.coords["series"].label == "retention time"
    assert np.allclose(signal.coords["x"].values, uv_wavelengths())
    assert np.allclose(signal.coords["series"].values, uv_times_minutes())
    expected = np.column_stack([uv_values(0), uv_values(1), uv_values(2)])
    assert np.allclose(signal.values, expected)

    vendor = dataset.metadata["vendor"]
    assert vendor["type"] == 131
    assert vendor["segment_count"] == 3
    assert vendor["x_label_count"] == 3
    assert vendor["units"] == "mAU"
    assert vendor["time_raw"] == list(SAMPLE_UV_TIMES_MS)
    assert vendor["time_unit"] == "min"
    assert vendor["time_scale"] == pytest.approx(60_000.0)
    assert vendor["time_scale_source"] == "csv_cross_check"
    assert "time_unit_unverified" not in vendor
    assert dataset.provenance.spec_revision == "uv-type-131"
    assert "time_unit_ms" in dataset.provenance.notes
    assert "time_unit_unverified" not in dataset.provenance.notes


def test_uv_series_axis_matches_the_captured_csv(tmp_path):
    path = _write(tmp_path, "DAD1.uv", build_uv_131(times=(120, 777_320)))

    series = plugin.reader(path).primary.coords["series"]

    assert series.unit == "min"
    assert series.values[0] == pytest.approx(0.002, abs=1e-12)
    assert series.values[-1] == pytest.approx(12.9553333333334, abs=1e-12)


def test_uv_wavelength_axis_is_the_segment_grid(tmp_path):
    path = _write(tmp_path, "DAD1.uv", build_uv_131())

    axis = plugin.reader(path).primary.coords["x"]

    expected = (3800 + 40 * np.arange(106)) / 20.0
    assert axis.unit == "nm"
    assert axis.values.tolist() == expected.tolist()
    assert axis.is_increasing()


@pytest.mark.parametrize(
    "times",
    [(60_000, 0), (0, 0), (-120, 60_000), (0, 90_000_000)],
    ids=["decreasing", "flat", "negative", "over-24h"],
)
def test_uv_unconfirmed_time_scale_keeps_the_raw_axis(tmp_path, times):
    path = _write(tmp_path, "DAD1.uv", build_uv_131(times=times))

    dataset = plugin.reader(path)
    series = dataset.primary.coords["series"]

    assert series.unit is None
    assert series.values.tolist() == [float(value) for value in times]
    vendor = dataset.metadata["vendor"]
    assert vendor["time_raw"] == list(times)
    assert vendor["time_unit_unverified"] is True
    assert "time_scale" not in vendor
    assert "time_unit_ms" not in dataset.provenance.notes
    assert "time_unit_unverified" in dataset.provenance.notes


def test_uv_single_segment_cannot_confirm_the_time_scale(tmp_path):
    path = _write(tmp_path, "DAD1.uv", build_uv_131(times=(120,)))

    dataset = plugin.reader(path)
    series = dataset.primary.coords["series"]

    assert series.unit is None
    assert series.values.tolist() == [120.0]
    assert dataset.metadata["vendor"]["time_unit_unverified"] is True


def test_uv_rejects_a_mismatched_wavelength_grid(tmp_path):
    raw = bytearray(build_uv_131())
    first_length = struct.unpack_from("<H", raw, UV_HEADER + 2)[0]
    second = UV_HEADER + first_length
    struct.pack_into("<H", raw, second + 10, 7960)
    path = _write(tmp_path, "DAD1.uv", bytes(raw))

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "segment 1" in str(info.value)
    assert "does not match" in str(info.value)


def test_uv_rejects_a_third_segment_grid_mismatch(tmp_path):
    raw = bytearray(build_uv_131())
    first_length = struct.unpack_from("<H", raw, UV_HEADER + 2)[0]
    second = UV_HEADER + first_length
    third = second + struct.unpack_from("<H", raw, second + 2)[0]
    struct.pack_into("<H", raw, third + 10, 7960)
    path = _write(tmp_path, "DAD1.uv", bytes(raw))

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "segment 2" in str(info.value)
    assert "does not match" in str(info.value)


def test_uv_rejects_an_unexpected_segment_label(tmp_path):
    raw = bytearray(build_uv_131())
    first_length = struct.unpack_from("<H", raw, UV_HEADER + 2)[0]
    second = UV_HEADER + first_length
    struct.pack_into("<H", raw, second, 68)
    path = _write(tmp_path, "DAD1.uv", bytes(raw))

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "segment label" in str(info.value)


def test_uv_requires_the_four_byte_terminator(tmp_path):
    path = _write(tmp_path, "DAD1.uv", build_uv_131()[:-4])

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "terminator" in str(info.value)


@pytest.mark.parametrize("at_or_past_eof", [False, True], ids=["past-eof", "at-eof"])
def test_uv_rejects_a_footer_offset_outside_the_data_area(tmp_path, at_or_past_eof):
    raw = bytearray(build_uv_131())
    footer = len(raw) if at_or_past_eof else len(raw) + 1
    struct.pack_into(">I", raw, 0x104, footer)
    path = _write(tmp_path, "DAD1.uv", bytes(raw))

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert info.value.offset == 0x104
    assert "footer offset" in str(info.value)


# --------------------------------------------------------------------------- #
# version rejection
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("type_no", ["8", "81"])
def test_unsupported_types_are_rejected_explicitly(tmp_path, type_no):
    path = _write(tmp_path, "old.ch", bytes(_header_with_type(type_no)))

    assert detect_chemstation_file(bytes(_header_with_type(type_no)), ".ch") is False
    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    message = str(info.value)
    assert "type 8/81" in message
    assert "not supported" in message


def test_unknown_type_is_rejected_with_its_number(tmp_path):
    path = _write(tmp_path, "unknown.ch", bytes(_header_with_type("999")))

    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "999" in str(info.value)
    assert "supported types" in str(info.value)


# --------------------------------------------------------------------------- #
# .D directories
# --------------------------------------------------------------------------- #


def test_reads_a_d_directory_with_multiple_channels(tmp_path):
    folder = build_chemstation_directory(tmp_path / "sample.D")

    dataset = read_dataset(folder, registry=Registry([plugin]))

    assert len(dataset.signals) == 3
    assert [signal.name for signal in dataset.signals] == ["DAD1I", "DAD1A", "FID1A"]
    assert dataset.primary.name == "DAD1A"
    assert dataset.primary.dims == ("x",)
    assert dataset.primary.n_points == 15
    assert dataset.signals[0].dims == ("x", "series")
    assert dataset.signals[0].coords["series"].unit == "min"

    vendor = dataset.metadata["vendor"]
    assert vendor["directory"] == "sample.D"
    assert [channel["file"] for channel in vendor["channels"]] == [
        "DAD1.uv",
        "DAD1A.ch",
        "FID1A.ch",
    ]
    assert vendor["instrument"] == "1100 Series"
    assert dataset.provenance is not None
    assert dataset.provenance.spec_revision == "directory"


def test_a_uv_only_directory_uses_the_first_uv_as_primary(tmp_path):
    folder = tmp_path / "uvonly.D"
    folder.mkdir()
    (folder / "DAD1.uv").write_bytes(build_uv_131())

    dataset = plugin.reader(folder)

    assert len(dataset.signals) == 1
    assert dataset.primary.dims == ("x", "series")
    assert dataset.primary.name == "DAD1I"
    assert dataset.primary_index == 0


def test_a_directory_without_channels_is_rejected(tmp_path):
    folder = tmp_path / "empty.D"
    folder.mkdir()

    with pytest.raises(FormatError) as info:
        plugin.reader(folder)

    assert "no .ch or .uv channels" in str(info.value)


def test_directory_detection_yields_to_acqus_or_procpar(tmp_path):
    from spectra_io import DirectoryFacts

    for marker in ("acqus", "procpar"):
        folder = tmp_path / f"{marker}.D"
        folder.mkdir()
        (folder / marker).write_bytes(b"##TITLE= synthetic\n")
        (folder / "FID1A.ch").write_bytes(build_ch_fid_179())
        facts = DirectoryFacts(
            path=folder,
            names=frozenset(p.name for p in folder.iterdir()),
            suffix=".d",
        )
        assert detect_chemstation_directory(facts) is False


def test_directory_detection_requires_the_d_suffix(tmp_path):
    folder = build_chemstation_directory(tmp_path / "renamed.dir")
    from spectra_io import DirectoryFacts

    facts = DirectoryFacts(
        path=folder, names=frozenset(p.name for p in folder.iterdir()), suffix=".dir"
    )

    assert detect_chemstation_directory(facts) is False


# --------------------------------------------------------------------------- #
# detection contract
# --------------------------------------------------------------------------- #


def test_detection_prefers_content_over_the_extension(tmp_path):
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_ch_fid_179())

    assert Registry([plugin]).detect(path).name == "agilent-chemstation"


def test_detection_works_on_the_4096_byte_probe_window():
    ch = build_ch_fid_179()
    uv = build_uv_131()

    assert len(ch) > 4096
    assert len(uv) > 4096
    assert detect_chemstation_file(ch[:4096], ".ch") is True
    assert detect_chemstation_file(uv[:4096], ".uv") is True


def test_detection_does_not_need_fields_beyond_the_probe_window():
    raw = bytearray(build_ch_fid_179())
    raw[0x104C] = 0
    raw[0x1075] = 0

    assert detect_chemstation_file(bytes(raw)[:4096], ".ch") is True


def test_segmented_channel_round_trips_delta_boundaries(tmp_path):
    values = [0, 32_767, -32_768, 1, -1]
    path = _write(tmp_path, "boundary.ch", build_ch_uv_130(values=values, last_ms=240_000))

    dataset = plugin.reader(path)

    assert dataset.y.tolist() == [float(value) for value in values]


def test_detection_cross_checks_suffix_and_type():
    assert detect_chemstation_file(build_ch_fid_179(), ".uv") is False
    assert detect_chemstation_file(build_uv_131(), ".ch") is False
    assert detect_chemstation_file(build_ch_fid_179(), ".ch") is True
    assert detect_chemstation_file(build_uv_131(), ".uv") is True


def test_detection_requires_at_least_0x180_bytes():
    raw = build_ch_fid_179()

    assert detect_chemstation_file(raw[:0x17F], ".ch") is False
    assert detect_chemstation_file(raw[:0x400], ".ch") is True


def test_detection_needs_a_vendor_field():
    raw = bytearray(build_ch_fid_179())
    for offset in (0x35A, 0xA0E, 0xC11):
        raw[offset] = 0

    assert detect_chemstation_file(bytes(raw), ".ch") is False


def test_uv_detection_needs_its_own_vendor_fields():
    raw = bytearray(build_uv_131())
    assert detect_chemstation_file(bytes(raw), ".uv") is True
    for offset in (0xC40, 0xFD7):
        raw[offset] = 0

    assert detect_chemstation_file(bytes(raw), ".uv") is False


def test_a_truncated_179_is_detected_by_head_then_rejected_by_size(tmp_path):
    raw = build_ch_fid_179()[:0x1000]
    path = _write(tmp_path, "short.ch", raw)

    assert detect_chemstation_file(raw, ".ch") is True
    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "truncated ChemStation .ch header" in str(info.value)


def test_a_truncated_uv_body_is_detected_then_rejected(tmp_path):
    raw = build_uv_131()[:UV_HEADER]
    path = _write(tmp_path, "short.uv", raw)

    assert detect_chemstation_file(raw, ".uv") is True
    with pytest.raises(FormatError) as info:
        plugin.reader(path)

    assert "truncated ChemStation .uv data body" in str(info.value)


def test_dot_d_is_not_a_declared_extension():
    assert ".ch" in plugin.extensions
    assert ".uv" in plugin.extensions
    assert ".d" not in plugin.extensions


def test_random_ch_bytes_fail_with_a_clear_error(tmp_path):
    path = tmp_path / "broken.ch"
    path.write_bytes(b"this is not a ChemStation header")

    with pytest.raises(FormatError) as info:
        read_dataset(path, registry=Registry([plugin]))

    assert "truncated" in str(info.value)


def test_dataset_metadata_is_a_mapping(tmp_path):
    path = _write(tmp_path, "FID1A.ch", build_ch_fid_179())

    dataset = plugin.reader(path)

    assert isinstance(dataset.metadata, Metadata)
    assert dataset.metadata.get_path("vendor.type") == 179


# --------------------------------------------------------------------------- #
# opt-in real files
# --------------------------------------------------------------------------- #


@pytest.mark.local_fixture
def test_real_chemstation_files_when_available():
    root = os.environ.get("SPECTRA_IO_LOCAL_FIXTURES")
    if not root:
        pytest.skip("SPECTRA_IO_LOCAL_FIXTURES is not set")
    base = Path(root)
    files = sorted(base.rglob("*.ch")) + sorted(base.rglob("*.uv"))
    if not files:
        pytest.skip(f"no .ch/.uv files under {base}")

    for path in files:
        dataset = plugin.reader(path)
        assert dataset.n_points > 0
        assert dataset.provenance is not None
