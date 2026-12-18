"""Tests for the TriVista .tvf plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.trivista_tvf import build_trivista_tvf
from spectra_io import FormatError
from spectra_io_trivista_tvf import plugin


def _write(tmp_path, **kwargs):
    path = tmp_path / "synthetic.tvf"
    path.write_text(build_trivista_tvf(**kwargs), encoding="utf-8")
    return path


def test_reads_a_single_spectrum(tmp_path):
    dataset = plugin.reader(_write(tmp_path))

    assert dataset.n_points == 64
    assert dataset.n_series == 1
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.y.ndim == 1


def test_the_band_is_where_it_should_be(tmp_path):
    dataset = plugin.reader(_write(tmp_path))
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 532.0) < 3.0


def test_frames_become_a_series_axis(tmp_path):
    dataset = plugin.reader(_write(tmp_path, n_frames=4))

    assert dataset.n_series == 4
    assert dataset.y.shape == (64, 4)
    assert dataset.z is not None
    assert dataset.z.size == 4


def test_each_frame_keeps_its_own_scale(tmp_path):
    dataset = plugin.reader(_write(tmp_path, n_frames=3))
    means = dataset.y.mean(axis=0)
    assert means[0] < means[1] < means[2]


def test_a_descending_axis_is_reordered(tmp_path):
    dataset = plugin.reader(_write(tmp_path, reverse=True))

    assert dataset.x.is_increasing()
    assert dataset.metadata["x.reordered"] is True
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 532.0) < 3.0


def test_acquisition_metadata_is_promoted(tmp_path):
    dataset = plugin.reader(_write(tmp_path, n_frames=2))

    assert dataset.metadata["tvf.laser_wavelength_nm"] == 532.0
    assert dataset.metadata["tvf.frames"] == 2
    assert dataset.metadata["tvf.accumulations"] == 10
    assert dataset.metadata["tvf.exposure_ms"] == 250.0
    assert dataset.metadata["tvf.record_time"] == "18/12/2026 10:15:30.5"
    assert dataset.metadata["tvf.glued"] is True
    assert dataset.metadata["tvf.info"]["Detector"]["Name"] == "Spec-10:100BR"


def test_frame_timestamps_are_reported(tmp_path):
    dataset = plugin.reader(_write(tmp_path, n_frames=3))
    assert len(dataset.metadata["tvf.frame_timestamps"]) == 3


def test_the_export_is_recognised_by_content(tmp_path):
    path = _write(tmp_path)
    head = path.read_bytes()[:4096]

    assert plugin.detector(head, ".tvf")
    assert not plugin.detector(head, ".txt")


def test_a_document_without_data_is_rejected(tmp_path):
    path = tmp_path / "broken.tvf"
    path.write_text('<?xml version="1.0"?><XmlMain><Documents/></XmlMain>', encoding="utf-8")

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_malformed_xml_is_rejected(tmp_path):
    path = tmp_path / "broken.tvf"
    path.write_text("<XmlMain><Documents>", encoding="utf-8")

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_axis_and_frames_must_agree(tmp_path):
    text = build_trivista_tvf(n_points=8).replace('ValueArray="8|', 'ValueArray="9|')
    path = tmp_path / "broken.tvf"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(FormatError):
        plugin.reader(path)
