"""Tests for the Thermo Fisher OMNIC plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.thermo_omnic import build_spa, build_spg, build_srs
from spectra_io_thermo_omnic import plugin


def test_reads_a_synthetic_spectrum(tmp_path):
    path = tmp_path / "synthetic.spa"
    path.write_bytes(build_spa(n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.n_series == 1
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == 400.0
    assert dataset.x.values[-1] == 4000.0
    assert dataset.x.unit == "cm-1"


def test_metadata_is_collected(tmp_path):
    path = tmp_path / "synthetic.spa"
    path.write_bytes(build_spa(n_points=32))

    dataset = plugin.reader(path)
    assert dataset.metadata["file.original_name"] == "synthetic.spa"
    assert dataset.metadata["omnic.data_kind"] == "absorbance"
    assert dataset.metadata["omnic.n_scans"] == 16
    assert "acq.datetime" in dataset.metadata


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.spa"
    path.write_bytes(build_spa(n_points=256))

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 1600.0) < 40.0


def test_reads_a_group_of_spectra(tmp_path):
    path = tmp_path / "group.spg"
    path.write_bytes(build_spg(n_spectra=3, n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.n_series == 3
    assert dataset.y.shape == (64, 3)
    assert dataset.metadata["omnic.spectrum_count"] == 3
    assert dataset.z is not None
    assert dataset.z.values.size == 3


def test_group_spectra_are_different(tmp_path):
    path = tmp_path / "group.spg"
    path.write_bytes(build_spg(n_spectra=2, n_points=32))

    dataset = plugin.reader(path)
    assert not np.allclose(dataset.y[:, 0], dataset.y[:, 1])


def test_reads_a_time_series(tmp_path):
    path = tmp_path / "series.srs"
    path.write_bytes(build_srs(n_spectra=3, n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.n_series == 3
    assert dataset.metadata["omnic.series_length"] == 3
    assert dataset.z is not None
    assert dataset.z.unit == "min"


def test_sample_and_background_interferograms_are_extra_signals(tmp_path):
    path = tmp_path / "interferograms.spa"
    path.write_bytes(build_spa(n_points=64, interferogram_points=32))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 3
    assert dataset.primary.role == "sample"
    assert dataset.interferogram is not None
    assert dataset.interferogram.name == "sample"
    assert dataset.interferogram.values.size == 32
    assert dataset.background is not None
    assert dataset.background.name == "background"
    assert dataset.background.values.size == 32
    assert np.allclose(dataset.background.values, dataset.interferogram.values * 2.0)


def test_unknown_files_are_rejected_clearly(tmp_path):
    from spectra_io import FormatError

    path = tmp_path / "mystery.spa"
    path.write_bytes(b"not an omnic file at all")
    try:
        plugin.reader(path)
    except FormatError as exc:
        assert "OMNIC" in str(exc)
    else:
        raise AssertionError("expected a FormatError")
