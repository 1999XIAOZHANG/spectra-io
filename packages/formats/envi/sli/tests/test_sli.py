"""Tests for the ENVI spectral library plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.envi_sli import build_hdr, build_sli
from spectra_io_envi_sli import plugin


def _write_library(tmp_path):
    path = tmp_path / "library.sli"
    path.write_bytes(build_sli(n_points=16, n_spectra=3))
    path.with_suffix(".hdr").write_text(build_hdr(n_points=16, n_spectra=3), encoding="utf-8")
    return path


def test_reads_a_library(tmp_path):
    path = _write_library(tmp_path)

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 3
    assert dataset.y.shape == (16, 3)
    assert dataset.x.unit == "nm"
    assert dataset.x.values[0] == 400.0


def test_the_spectra_names_are_kept(tmp_path):
    path = _write_library(tmp_path)

    dataset = plugin.reader(path)
    assert dataset.metadata["envi.spectra_names"] == ["sample_0", "sample_1", "sample_2"]


def test_a_missing_header_is_reported(tmp_path):
    from spectra_io import FormatError

    path = tmp_path / "library.sli"
    path.write_bytes(build_sli(n_points=8))
    try:
        plugin.reader(path)
    except FormatError as exc:
        assert "hdr" in str(exc)
    else:
        raise AssertionError("expected a FormatError")


def test_peak_is_where_it_should_be(tmp_path):
    path = _write_library(tmp_path)

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y[:, 0]))
    assert abs(dataset.x.values[peak] - 470.0) < 20.0
