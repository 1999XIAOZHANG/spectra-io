"""Tests for the Thermo Fisher OMNIC plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.thermo_omnic import build_spa, build_spg, build_srs, build_srsx
from spectra_io import FormatError
from spectra_io_thermo_omnic import plugin
from spectra_io_thermo_omnic.constants import DIRECTORY_OFFSET, SERIES_ANCHOR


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
    path = tmp_path / "mystery.spa"
    path.write_bytes(b"not an omnic file at all")
    try:
        plugin.reader(path)
    except FormatError as exc:
        assert "OMNIC" in str(exc)
    else:
        raise AssertionError("expected a FormatError")


def test_srsx_is_read_with_the_series_layout(tmp_path):
    path = tmp_path / "series.srsx"
    path.write_bytes(build_srsx(n_spectra=4, n_points=32))

    dataset = plugin.reader(path)

    assert dataset.n_points == 32
    assert dataset.n_series == 4
    assert dataset.z is not None and dataset.z.unit == "min"
    assert dataset.metadata["omnic.container"] == "series"
    assert dataset.metadata["omnic.series_variant"] == "srsx"
    assert dataset.metadata["omnic.extension_matches_content"] is True
    assert dataset.metadata["omnic.navigation_axis_decoded"] is False


def test_srs_reports_its_own_variant(tmp_path):
    path = tmp_path / "series.srs"
    path.write_bytes(build_srs(n_spectra=2, n_points=16))

    dataset = plugin.reader(path)

    assert dataset.metadata["omnic.series_variant"] == "srs"
    assert "omnic.navigation_axis_decoded" not in dataset.metadata


def test_spa_and_spg_are_told_apart_by_content_not_suffix(tmp_path):
    group_as_spa = tmp_path / "group.spa"
    group_as_spa.write_bytes(build_spg(n_spectra=3, n_points=16))
    dataset = plugin.reader(group_as_spa)
    assert dataset.metadata["omnic.container"] == "spg"
    assert dataset.metadata["omnic.extension_matches_content"] is False
    assert dataset.metadata["omnic.extension_mismatch"]["suffix"] == ".spa"

    single_as_srs = tmp_path / "single.srs"
    single_as_srs.write_bytes(build_spa(n_points=16))
    dataset = plugin.reader(single_as_srs)
    assert dataset.metadata["omnic.container"] == "spa"
    assert dataset.metadata["omnic.extension_matches_content"] is False


def test_srsx_without_the_series_signature_is_rejected(tmp_path):
    path = tmp_path / "broken.srsx"
    path.write_bytes(b"neither a spectrum nor a series")

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_srs_with_fewer_than_three_anchors_is_rejected(tmp_path):
    raw = build_srs(n_spectra=2, n_points=8)
    positions: list[int] = []
    start = 0
    while True:
        index = raw.find(SERIES_ANCHOR, start)
        if index == -1:
            break
        positions.append(index)
        start = index + 1
    assert len(positions) == 3

    path = tmp_path / "broken.srs"
    path.write_bytes(raw[: positions[-1]])

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_spg_with_mismatched_header_and_data_counts_is_rejected(tmp_path):
    raw = bytearray(build_spg(n_spectra=2, n_points=16))
    raw[DIRECTORY_OFFSET + 16] = 2  # turn the first title entry into a header

    path = tmp_path / "broken.spg"
    path.write_bytes(bytes(raw))

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_empty_interferogram_blocks_are_ignored(tmp_path):
    path = tmp_path / "empty-interferograms.spa"
    path.write_bytes(build_spa(n_points=16, interferogram_points=0))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 1
    assert dataset.roles == ("sample",)
