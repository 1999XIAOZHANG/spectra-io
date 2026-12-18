"""Tests for the AnIML XML plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.animl import build_animl, build_animl_uneven_axes
from spectra_io import FormatError
from spectra_io_animl import plugin


def _write(tmp_path, text):
    path = tmp_path / "synthetic.animl"
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_a_single_spectrum(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_animl()))

    assert dataset.n_points == 32
    assert dataset.n_series == 1
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.metadata["y.label"] == "Absorbance"


def test_the_document_metadata_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_animl()))

    assert dataset.metadata["sample.id"] == "SAMPLE-1"
    assert dataset.metadata["animl.technique"] == "UV/VIS Spectroscopy"
    assert dataset.metadata["animl.x_axis_category"] == "Wavelength"
    assert dataset.metadata["animl.n_spectra"] == 1


def test_a_shared_axis_becomes_a_series_dimension(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_animl(n_spectra=3)))

    assert dataset.n_series == 3
    assert dataset.y.shape == (32, 3)
    assert dataset.z is not None


def test_each_spectrum_keeps_its_own_scale(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_animl(n_spectra=3)))
    peaks = dataset.y.max(axis=0)
    assert peaks[0] < peaks[1] < peaks[2]


def test_a_descending_axis_is_reordered(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_animl(reverse=True)))

    assert dataset.x.is_increasing()
    assert dataset.metadata["x.reordered"] is True


def test_uneven_axes_become_separate_signals(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_animl_uneven_axes()))

    assert len(dataset.signals) == 2
    assert dataset.n_points == 16
    assert dataset.signals[1].name == "spectrum 2"


def test_the_band_is_where_it_should_be(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_animl()))
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 560.0) < 15.0


def test_the_document_is_recognised_by_content(tmp_path):
    head = _write(tmp_path, build_animl()).read_bytes()[:4096]

    assert plugin.detector(head, ".animl")
    assert not plugin.detector(head, ".tvf")


def test_a_document_without_results_is_rejected(tmp_path):
    path = _write(
        tmp_path,
        '<?xml version="1.0"?><AnIML version="1.0"><Experiment/></AnIML>',
    )

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_a_foreign_root_element_is_rejected(tmp_path):
    path = _write(tmp_path, '<?xml version="1.0"?><mzML version="1.1"/>')

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_malformed_xml_is_rejected(tmp_path):
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, "<AnIML><Experiment>"))
