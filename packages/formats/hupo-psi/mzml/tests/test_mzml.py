"""Tests for the mzML MS1 plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.mzml import build_mzml, build_mzml_uneven, intensities, mz_values
from spectra_io import FormatError, KnownButRejectedError
from spectra_io_mzml import plugin


def _write(tmp_path, text):
    path = tmp_path / "synthetic.mzml"
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_every_ms1_spectrum(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_mzml(n_spectra=3)))

    assert dataset.n_points == 24
    assert dataset.n_series == 3
    assert dataset.x.unit == "m/z"
    assert dataset.x.is_increasing()


def test_the_ms2_spectrum_is_skipped(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_mzml(n_spectra=3, include_ms2=True)))

    assert dataset.metadata["mzml.n_spectra"] == 3
    assert dataset.n_series == 3


def test_intensities_match_the_encoded_arrays(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_mzml(n_spectra=3)))

    expected = intensities(mz_values(n_points=24), scale=1.0)
    assert np.allclose(dataset.y[:, 0], expected)


def test_a_zlib_and_float32_array_is_decoded(tmp_path):
    text = build_mzml(n_spectra=3)
    assert "referenceableParamGroupRef" in text

    dataset = plugin.reader(_write(tmp_path, text))

    assert dataset.metadata["mzml.compression"] == "zlib"
    expected = intensities(mz_values(n_points=24), scale=1.2)
    assert np.allclose(dataset.y[:, 1], expected, rtol=1e-5)


def test_the_scan_time_is_converted_to_seconds(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_mzml(n_spectra=3)))

    assert np.allclose(dataset.metadata["mzml.retention_times_s"], [30.0, 45.0, 60.0])


def test_the_spectrum_metadata_is_reported(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_mzml(n_spectra=2)))

    assert dataset.metadata["mzml.ms_level"] == 1
    assert dataset.metadata["mzml.spectrum_type"] == "centroid"
    assert dataset.metadata["mzml.id"] == "scan=1"


def test_uneven_axes_become_separate_signals(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_mzml_uneven()))

    assert len(dataset.signals) == 2
    assert dataset.n_points == 12
    assert dataset.signals[1].name == "scan 2"


def test_a_document_without_ms1_is_rejected(tmp_path):
    path = _write(tmp_path, build_mzml(n_spectra=0, include_ms2=True))

    with pytest.raises(KnownButRejectedError):
        plugin.reader(path)


def test_an_ms2_only_document_is_not_claimed_by_the_reader(tmp_path):
    head = _write(tmp_path, build_mzml(n_spectra=0, include_ms2=True)).read_bytes()[:4096]

    assert not plugin.detector(head, ".mzml")


def test_a_broken_binary_array_is_rejected(tmp_path):
    text = build_mzml(n_spectra=1).replace("<binary>", "<binary>not base64! ")
    path = _write(tmp_path, text)

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_malformed_xml_is_rejected(tmp_path):
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, "<mzML><run>"))


def test_the_document_is_recognised_by_content(tmp_path):
    head = _write(tmp_path, build_mzml()).read_bytes()[:4096]

    assert plugin.detector(head, ".mzml")
    assert not plugin.detector(head, ".animl")
