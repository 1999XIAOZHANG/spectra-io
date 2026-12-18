"""Tests for the VIAVI MicroNIR ``.sam`` plugin."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from fixtures_gen.viavi_micronir_sam import (
    FIRST_WAVELENGTH,
    LAST_WAVELENGTH,
    build_sam,
)
from spectra_io import FormatError, Registry
from spectra_io_thermo_grams import plugin as grams_plugin
from spectra_io_viavi_micronir_sam import plugin

ROOT = Path(__file__).resolve().parents[5]


def _write(tmp_path, data, name="synthetic.sam"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_one_file_yields_absorbance_and_raw_signals(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_sam()))

    assert len(dataset.signals) == 2
    absorbance, raw = dataset.signals
    assert absorbance.name == "absorbance"
    assert absorbance.role == "sample"
    assert absorbance.n_points == 125
    assert raw.name == "raw_single_beam"
    assert raw.role == "raw"
    assert raw.n_points == 128


def test_the_absorbance_axis_is_interpolated_from_the_endpoints(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_sam()))

    assert dataset.x.unit == "nm"
    assert dataset.x.values[0] == pytest.approx(FIRST_WAVELENGTH)
    assert dataset.x.values[-1] == pytest.approx(LAST_WAVELENGTH)
    assert dataset.metadata["viavi.wavelength_source"] == "interpolated_from_endpoints"
    expected = np.linspace(FIRST_WAVELENGTH, LAST_WAVELENGTH, 125)
    assert np.allclose(dataset.x.values, expected)


def test_the_absorbance_band_is_where_it_should_be(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_sam()))
    peak = int(np.argmax(dataset.y))

    assert abs(dataset.x.values[peak] - 1200.0) < 40.0


def test_the_raw_signal_keeps_a_pixel_axis(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_sam()))
    raw = dataset.signals[1]

    assert raw.x.unit == "pixel"
    assert raw.x.values[0] == 0.0
    assert raw.x.values[-1] == 127.0
    assert np.all(np.diff(raw.x.values) == 1.0)


def test_the_header_metadata_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_sam()))

    assert dataset.metadata["sample.id"] == "SYNTHETIC-SAM"
    assert dataset.metadata["instrument.serial"] == "SN-0001"
    assert dataset.metadata["viavi.version"] == "3.1.0.0"
    assert dataset.metadata["viavi.instrument_model"] == 1700
    assert dataset.metadata["viavi.channel_count"] == 125
    assert dataset.metadata["viavi.raw_pixel_count"] == 128
    assert dataset.metadata["viavi.header_reverse_engineered"] is True
    assert dataset.metadata["viavi.confidence"] == "reported"
    assert dataset.metadata["acquired_at"].startswith("2026-12-19T10:00:00")
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "viavi-micronir-sam"


def test_the_container_is_recognised_by_its_tag(tmp_path):
    head = build_sam()[:64]

    assert plugin.detector(head, ".sam")
    assert plugin.detector(head, "")
    assert not plugin.detector(head, ".spc")
    assert not plugin.detector(b"\x00\x01\x02", ".sam")


def test_a_sam_file_is_no_longer_claimed_by_grams_spc(tmp_path):
    path = _write(tmp_path, build_sam())
    registry = Registry([plugin, grams_plugin])

    assert registry.detect(path).name == "viavi-micronir-sam"


def test_an_spc_file_is_still_claimed_by_grams_spc(tmp_path):
    from fixtures_gen.thermo_grams import build_spc

    path = tmp_path / "sample.spc"
    path.write_bytes(build_spc(n_points=8))
    registry = Registry([plugin, grams_plugin])

    assert registry.detect(path).name == "thermo-grams"


def test_a_file_without_the_tag_is_rejected(tmp_path):
    with pytest.raises(FormatError) as info:
        plugin.reader(_write(tmp_path, b"not a micronir file"))

    assert "MicroNIR" in str(info.value)
    assert "CSV" in str(info.value)


def test_a_truncated_container_is_rejected(tmp_path):
    data = build_sam()
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, data[: len(data) // 2]))


def test_an_implausible_channel_count_is_rejected(tmp_path):
    data = bytearray(build_sam())
    # The channel count is the second int32 after the two leading strings.
    offset = 1 + 4 + 1 + 7
    data[offset + 4 : offset + 8] = (99999).to_bytes(4, "little", signed=True)
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, bytes(data)))


def test_a_container_without_an_mnir_tag_is_rejected(tmp_path):
    data = b"\x04XXXX" + build_sam()[5:]
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, data))


def test_the_committed_fixture_matches_the_generator():
    fixture = ROOT / "tests" / "fixtures" / "viavi-micronir-sam" / "sample.sam"

    assert fixture.read_bytes() == build_sam()
    dataset = plugin.reader(fixture)
    assert dataset.metadata["viavi.channel_count"] == 125
    assert len(dataset.signals) == 2
