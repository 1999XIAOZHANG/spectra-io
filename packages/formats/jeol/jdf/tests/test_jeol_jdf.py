"""Tests for the JEOL Delta JDF plugin."""

from __future__ import annotations

import struct

import numpy as np
import pytest
from fixtures_gen.jeol_jdf import (
    AXIS_TPPI,
    DATA_TYPE_32BIT,
    build_jeol_jdf,
    fid_values,
    generate_jeol_jdf,
)
from spectra_io import FormatError, Registry
from spectra_io_jeol_jdf import plugin

POINTS = 256
SWEEP_HZ = 10000.0


def _write(tmp_path, data: bytes, name: str = "sample.jdf"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _expected(imaginary: bool = False) -> np.ndarray:
    return np.asarray(fid_values(POINTS, SWEEP_HZ, imaginary=imaginary), dtype=np.float64)


def test_reads_a_synthetic_fid(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_jeol_jdf()))

    assert dataset.n_points == POINTS
    assert len(dataset.signals) == 2
    assert dataset.x.unit == "s"
    assert dataset.x.label == "time"
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == 0.0
    assert dataset.x.values[1] == pytest.approx(1.0 / SWEEP_HZ)
    assert dataset.signals[0].role == "fid"
    assert dataset.signals[0].name == "fid"
    assert np.array_equal(dataset.y, _expected())


def test_the_imaginary_section_is_a_second_signal(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_jeol_jdf()))

    real, imaginary = dataset.signals
    assert real.role == "fid"
    assert imaginary.role == "unknown"
    assert imaginary.name == "fid imaginary"
    assert np.array_equal(real.values, _expected())
    assert np.array_equal(imaginary.values, _expected(imaginary=True))
    assert np.array_equal(real.coords["x"].values, imaginary.coords["x"].values)


def test_a_real_axis_has_one_signal(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_jeol_jdf(complex_axis=False)))

    assert len(dataset.signals) == 1
    assert dataset.signals[0].role == "fid"
    assert dataset.metadata["jeol.complex"] is False
    assert dataset.metadata["jeol.data_sections"] == ["re"]


def test_a_real_complex_axis_is_read_as_two_sections(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_jeol_jdf(axis_type=4)))

    assert len(dataset.signals) == 2
    assert dataset.metadata["jeol.axis_type"] == "Real_Complex"
    assert np.array_equal(dataset.signals[1].values, _expected(imaginary=True))


def test_the_header_and_parameter_metadata_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_jeol_jdf()))
    metadata = dataset.metadata

    assert metadata["jeol.file_identifier"] == "JEOL.NMR"
    assert metadata["jeol.version"] == "1.2"
    assert metadata["jeol.endian"] == "little"
    assert metadata["jeol.data_type"] == "64Bit Float"
    assert metadata["jeol.data_format"] == "One_D"
    assert metadata["jeol.axis_type"] == "Complex"
    assert metadata["jeol.points"] == POINTS
    assert metadata["jeol.nucleus"] == "1H"
    assert metadata["jeol.sample_id"] == "SYNTHETIC-JDF"
    assert metadata["jeol.solvent"] == "DMSO-D6"
    assert metadata["jeol.experiment"] == "single_pulse_dec"
    assert metadata["jeol.scans"] == 8
    assert metadata["jeol.digital_filter_factor"] == 16
    assert metadata["jeol.x_sweep_hz"] == pytest.approx(SWEEP_HZ)
    assert metadata["jeol.x_freq_hz"] == pytest.approx(400_000_000.0)
    assert metadata["jeol.x_offset_ppm"] == pytest.approx(9.0)
    assert metadata["jeol.x_acq_time_s"] == pytest.approx(POINTS / SWEEP_HZ)
    assert metadata["jeol.field_strength_t"] == pytest.approx(9.389766)
    assert metadata["jeol.temperature_c"] == pytest.approx(25.0)
    assert metadata["jeol.temperature_k"] == pytest.approx(298.15)
    assert metadata["jeol.relaxation_delay_s"] == pytest.approx(56.0)
    assert metadata["jeol.pulse_width_90_s"] == pytest.approx(6.618e-6)
    assert metadata["jeol.creation_date"] == "2026-01-01"
    assert metadata["jeol.title"] == "synthetic JEOL JDF 1D FID"
    assert metadata["jeol.parameters"]["X_SWEEP"] == pytest.approx(SWEEP_HZ)
    assert metadata["x.unit"] == "s"


def test_the_32_bit_data_type_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_jeol_jdf(data_type=DATA_TYPE_32BIT)))

    expected = np.asarray([np.float32(value) for value in fid_values(POINTS, SWEEP_HZ)])
    assert np.array_equal(dataset.y, expected.astype(np.float64))
    assert dataset.metadata["jeol.data_type"] == "32Bit Float"


def test_both_endian_variants_read_the_same_values(tmp_path):
    big = plugin.reader(_write(tmp_path, build_jeol_jdf(endian="big"), name="big.jdf"))
    little = plugin.reader(_write(tmp_path, build_jeol_jdf(endian="little"), name="little.jdf"))

    assert big.metadata["jeol.endian"] == "big"
    assert little.metadata["jeol.endian"] == "little"
    assert np.array_equal(big.x.values, little.x.values)
    assert np.array_equal(big.y, little.y)


def test_provenance_names_the_format_and_version(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_jeol_jdf()))

    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "jeol-jdf"
    assert dataset.provenance.producer == "JEOL Delta"
    assert dataset.provenance.spec_revision == "JDF 1.2"
    assert any("MIT" in note for note in dataset.provenance.notes)


def test_a_2d_file_is_refused_by_name(tmp_path):
    data = build_jeol_jdf(data_format=2, dimension=2)

    with pytest.raises(FormatError) as info:
        plugin.reader(_write(tmp_path, data))
    assert "Two_D JDF" in str(info.value)
    assert "2 dimensions" in str(info.value)
    assert info.value.format_name == "jeol-jdf"


def test_a_frequency_domain_file_is_refused(tmp_path):
    with pytest.raises(FormatError, match="frequency-domain"):
        plugin.reader(_write(tmp_path, build_jeol_jdf(unit="Ppm")))


@pytest.mark.parametrize("axis_type", [AXIS_TPPI, 0, 5], ids=["tppi", "none", "envelope"])
def test_unverified_axis_encodings_are_refused(tmp_path, axis_type):
    with pytest.raises(FormatError, match="dataAxisType"):
        plugin.reader(_write(tmp_path, build_jeol_jdf(axis_type=axis_type)))


def test_a_missing_sweep_is_refused(tmp_path):
    data = build_jeol_jdf(include_sweep=False)

    with pytest.raises(FormatError, match="X_SWEEP"):
        plugin.reader(_write(tmp_path, data))


def test_a_truncated_header_is_refused(tmp_path):
    with pytest.raises(FormatError, match="shorter than"):
        plugin.reader(_write(tmp_path, build_jeol_jdf()[:800]))


def test_a_truncated_data_section_is_refused(tmp_path):
    data = build_jeol_jdf()[:-32]

    with pytest.raises(FormatError, match="truncated"):
        plugin.reader(_write(tmp_path, data))


def test_a_file_without_the_identifier_is_refused(tmp_path):
    data = b"NOTJEOL!" + build_jeol_jdf()[8:]

    with pytest.raises(FormatError, match="not a JEOL"):
        plugin.reader(_write(tmp_path, data))


def test_an_unverified_major_version_is_refused(tmp_path):
    data = bytearray(build_jeol_jdf())
    data[9] = 2

    with pytest.raises(FormatError, match="verified 1.x"):
        plugin.reader(_write(tmp_path, bytes(data)))


def test_an_out_of_range_parameter_table_is_refused(tmp_path):
    data = bytearray(build_jeol_jdf())
    struct.pack_into(">I", data, 1212, len(data) + 100)

    with pytest.raises(FormatError, match="parameter table"):
        plugin.reader(_write(tmp_path, bytes(data)))


def test_an_unexpected_parameter_entry_size_is_refused(tmp_path):
    data = bytearray(build_jeol_jdf(endian="little"))
    struct.pack_into("<I", data, 1360, 32)

    with pytest.raises(FormatError, match="parameter entries"):
        plugin.reader(_write(tmp_path, bytes(data)))


def test_the_magic_is_detected_without_the_extension(tmp_path):
    registry = Registry([plugin])
    path = _write(tmp_path, build_jeol_jdf(), name="mystery.bin")

    assert registry.detect(path).name == "jeol-jdf"


def test_the_extension_alone_claims_the_file_then_the_reader_refuses_it(tmp_path):
    registry = Registry([plugin])
    path = _write(tmp_path, b"not a JEOL file", name="sample.jdf")

    assert registry.detect(path).name == "jeol-jdf"
    with pytest.raises(FormatError, match="not a JEOL"):
        plugin.reader(path)


def test_the_generator_is_deterministic(tmp_path):
    first = tmp_path / "first.jdf"
    second = tmp_path / "second.jdf"
    generate_jeol_jdf(first)
    generate_jeol_jdf(second)

    assert first.read_bytes() == second.read_bytes()
    assert plugin.reader(first).n_points == POINTS
