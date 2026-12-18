"""Tests for the Bruker BES3T / ESP EPR plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.bruker_bes3t import (
    build_bes3t_data,
    build_bes3t_descriptor,
    build_bes3t_pair,
    build_esp_pair,
    build_esp_par,
    build_esp_spc,
)
from fixtures_gen.thermo_grams import build_spc
from spectra_io import FormatError, Registry, UnknownFormatError, read_dataset
from spectra_io_bruker_bes3t import plugin


def test_plugin_contract():
    assert plugin.name == "bruker-bes3t"
    assert plugin.vendor == "Bruker"
    assert plugin.experimental is True
    assert plugin.can_read
    assert ".par" in plugin.extensions


def test_reads_bes3t_pair_fixture(tmp_path):
    path = build_bes3t_pair(tmp_path, n_points=128)

    dataset = plugin.reader(path)

    assert dataset.n_points == 128
    assert dataset.x.is_increasing()
    assert dataset.x.unit == "mT"
    assert dataset.signals[0].role == "sample"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "bruker-bes3t"


def test_reads_esp_pair_fixture(tmp_path):
    path = build_esp_pair(tmp_path, n_points=96)

    dataset = read_dataset(path, registry=Registry([plugin]))

    assert dataset.n_points == 96
    assert dataset.x.unit == "mT"
    assert dataset.metadata["esp.data_kind"].startswith("WinEPR")
    assert dataset.provenance.format_name == "bruker-bes3t"


def test_esp_legacy_int32_big_endian_variant(tmp_path):
    path = build_esp_pair(tmp_path, n_points=64, dos_format=False)

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.metadata["esp.data_kind"].startswith("ESP int32")
    assert np.all(np.isfinite(dataset.y))


def test_bes3t_complex_pair_keeps_the_real_channel(tmp_path):
    path = build_bes3t_pair(tmp_path, n_points=64, complex_data=True)

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.metadata["bes3t.complex"] is True


def test_gauss_axis_is_normalised_to_millitesla(tmp_path):
    path = build_bes3t_pair(tmp_path, n_points=32, xmin=3300.0, xwid=200.0, unit="G")

    dataset = plugin.reader(path)

    assert dataset.x.unit == "mT"
    assert dataset.x.values[0] == pytest.approx(330.0)
    assert dataset.x.values[-1] == pytest.approx(350.0)
    assert dataset.metadata["bes3t.x.unit_original"] == "G"


def test_bes3t_descriptor_is_detected_from_content(tmp_path):
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_bes3t_descriptor(n_points=16) + b"\n")

    assert Registry([plugin]).detect(path) is plugin


def test_esp_parameter_file_is_detected_from_content(tmp_path):
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_esp_par(n_points=16))

    assert Registry([plugin]).detect(path) is plugin


def test_thermal_analysis_dsc_is_not_claimed(tmp_path):
    """A TA DSC binary with the same extension must stay unknown."""
    path = tmp_path / "thermal.dsc"
    path.write_bytes(b"\x00\x01TA DSC THERMAL ANALYSIS\x00" + bytes(range(64)))

    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(path)


def test_grams_spc_is_not_stolen_by_bes3t(tmp_path):
    from spectra_io_thermo_grams import plugin as grams_plugin

    path = tmp_path / "sample.spc"
    path.write_bytes(build_spc(n_points=32))

    registry = Registry([plugin, grams_plugin])
    assert registry.detect(path).name == "thermo-grams"
    assert (tmp_path / "sample.spc").suffix == ".spc"


def test_a_bare_bes3t_spc_is_not_claimed(tmp_path):
    path = tmp_path / "sample.spc"
    path.write_bytes(build_esp_spc(n_points=32))

    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(path)


def test_missing_companion_raises_a_format_error(tmp_path):
    path = tmp_path / "sample.dsc"
    path.write_bytes(build_bes3t_descriptor(n_points=16))

    with pytest.raises(FormatError, match="missing .dta"):
        plugin.reader(path)


def test_truncated_payload_raises_a_format_error(tmp_path):
    path = build_bes3t_pair(tmp_path, n_points=64)
    (tmp_path / "sample.dta").write_bytes(build_bes3t_data(n_points=8))

    with pytest.raises(FormatError, match="truncated"):
        plugin.reader(path)


def test_missing_desc_key_is_refused(tmp_path):
    text = build_bes3t_descriptor(n_points=16).decode("ascii").replace("IKKF\tREAL\n", "")
    path = tmp_path / "sample.dsc"
    path.write_text(text, encoding="ascii")
    (tmp_path / "sample.dta").write_bytes(build_bes3t_data(n_points=16))

    with pytest.raises(FormatError, match="IKKF"):
        plugin.reader(path)


def test_unknown_byte_order_is_refused(tmp_path):
    text = build_bes3t_descriptor(n_points=16).decode("ascii").replace("BSEQ\tLIT", "BSEQ\tXYZ")
    path = tmp_path / "sample.dsc"
    path.write_text(text, encoding="ascii")
    (tmp_path / "sample.dta").write_bytes(build_bes3t_data(n_points=16))

    with pytest.raises(FormatError, match="BSEQ"):
        plugin.reader(path)


def test_pair_can_be_opened_from_the_data_side(tmp_path):
    build_bes3t_pair(tmp_path, n_points=32)

    dataset = plugin.reader(tmp_path / "sample.dta")

    assert dataset.n_points == 32


def test_esp_spc_binary_is_float32_for_dos_files(tmp_path):
    build_esp_pair(tmp_path, n_points=16)
    raw = (tmp_path / "sample.spc").read_bytes()
    assert len(raw) == 16 * 4
    assert np.frombuffer(raw, dtype="<f4").size == 16
