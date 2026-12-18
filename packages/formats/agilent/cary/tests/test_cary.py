"""Tests for the Varian / Agilent Cary reader."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.agilent_cary import (
    build_bsw,
    build_cary,
    spectrum_axis,
    spectrum_values,
)
from spectra_io import FormatError, Registry, read_dataset
from spectra_io_agilent_cary import MAGIC, plugin


def _write(tmp_path, name, payload):
    path = tmp_path / name
    path.write_bytes(payload)
    return path


def test_reads_a_single_spectrum(tmp_path):
    path = _write(tmp_path, "scan.dsw", build_cary(n_points=64))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 1
    signal = dataset.primary
    assert signal.n_points == 64
    assert signal.x.unit == "nm"
    assert signal.role == "sample"
    assert signal.name == "Sample"
    assert np.allclose(
        signal.x.values, np.asarray(spectrum_axis(n_points=64))[::-1], rtol=0, atol=1e-4
    )
    assert np.allclose(
        signal.values, np.asarray(spectrum_values(n_points=64))[::-1], rtol=0, atol=1e-5
    )
    assert signal.x.is_increasing()
    assert dataset.metadata["cary.file_type"] == "DSW"
    assert dataset.metadata["cary.spectrum_count"] == 1
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "agilent-cary"


def test_reads_a_batch_file(tmp_path):
    path = _write(tmp_path, "batch.bsw", build_bsw(n_spectra=3, n_points=48))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 3
    assert dataset.metadata["cary.file_type"] == "BSW"
    assert [signal.name for signal in dataset.signals] == [
        "Sample 1",
        "Sample 2",
        "Sample 3",
    ]
    for index, signal in enumerate(dataset.signals):
        expected = np.asarray(spectrum_values(n_points=48, scale=1.0 + 0.25 * index))[::-1]
        assert np.allclose(signal.values, expected, rtol=0, atol=1e-5)
        assert signal.x.is_increasing()


def test_an_increasing_sweep_is_kept(tmp_path):
    path = _write(tmp_path, "increasing.dsw", build_cary(n_points=40, start=200.0, stop=800.0))

    dataset = plugin.reader(path)

    signal = dataset.primary
    assert signal.x.values[0] == pytest.approx(200.0, abs=1e-4)
    assert signal.x.values[-1] == pytest.approx(800.0, abs=1e-4)
    assert "cary.spectrum.0.reversed" not in dataset.metadata


def test_text_metadata_is_kept(tmp_path):
    path = _write(
        tmp_path,
        "scan.dsw",
        build_cary(n_points=32, instrument="Cary 5000", software="3.00(182)"),
    )

    dataset = plugin.reader(path)

    assert dataset.metadata["cary.spectrum.0.Instrument"] == "Cary 5000"
    assert dataset.metadata["cary.spectrum.0.Scan Software Version"] == "3.00(182)"
    assert dataset.metadata["cary.data_interval"] == pytest.approx(600.0 / 31.0, rel=1e-6)


def test_a_wrong_magic_is_rejected_with_a_suggestion(tmp_path):
    path = _write(tmp_path, "scan.dsw", b"not a cary file")

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert "Varian UV-VIS-NIR" in str(excinfo.value)
    assert "JCAMP-DX" in str(excinfo.value)


def test_a_header_without_data_is_rejected(tmp_path):
    path = _write(tmp_path, "empty.dsw", build_cary(n_points=64)[:100])

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert "spectral block" in str(excinfo.value)


def test_detection_is_by_content(tmp_path):
    registry = Registry([plugin])
    path = _write(tmp_path, "mystery.bin", build_cary(n_points=32))

    with open(path, "rb") as handle:
        head = handle.read(64)

    assert head.startswith(MAGIC)
    assert registry.detect(path).name == "agilent-cary"
    assert read_dataset(path, registry=registry).n_points == 32
