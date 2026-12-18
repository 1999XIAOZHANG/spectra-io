"""Tests for the MATLAB/RData plugin."""

from __future__ import annotations

import gzip

import numpy as np
import pytest
from fixtures_gen.matlab import build_mat, build_mat_v7, build_rdata
from spectra_io import FormatError, default_registry, read_dataset
from spectra_io_matlab import plugin, read_matlab


def test_mat_v5_numeric_arrays(tmp_path):
    path = tmp_path / "spectra.mat"
    path.write_bytes(build_mat(points=8, series=2))

    dataset = read_matlab(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.metadata["mat.x_variable"] == "wavelength"
    assert dataset.metadata["mat.y_variable"] == "spectra"
    assert np.allclose(dataset.y[:, 1], dataset.y[:, 0] * 1.5, atol=1e-6) is False


def test_mat_v7_compressed_elements(tmp_path):
    path = tmp_path / "v7.mat"
    path.write_bytes(build_mat_v7(points=8, series=2))

    dataset = read_matlab(path)

    assert dataset.metadata["mat.version"] == 0x0200
    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"


def test_rdata_numeric_vectors_and_matrix(tmp_path):
    path = tmp_path / "spectra.rda"
    path.write_bytes(build_rdata(points=8, series=2))

    dataset = read_matlab(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.metadata["mat.container"] == "rdata"
    assert dataset.x.unit == "nm"


def test_rdata_is_detected_by_content(tmp_path):
    path = tmp_path / "spectra.rda"
    path.write_bytes(build_rdata(points=8, series=2))

    dataset = read_dataset(path, registry=default_registry())

    assert dataset.metadata["mat.container"] == "rdata"


def test_rdata_gzip_wrapper(tmp_path):
    path = tmp_path / "spectra.rda"
    path.write_bytes(gzip.compress(build_rdata(points=6, series=1)))

    dataset = read_matlab(path)

    assert dataset.n_points == 6
    assert dataset.n_series == 1


def test_mat_v73_is_rejected_with_a_clear_message(tmp_path):
    path = tmp_path / "v73.mat"
    path.write_bytes(b"\x89HDF\r\n\x1a\n" + b"\x00" * 128)

    with pytest.raises(FormatError, match="v7.3"):
        read_matlab(path)


def test_plugin_declares_mat_and_rdata_extensions():
    assert ".mat" in plugin.extensions
    assert ".rda" in plugin.extensions
    assert plugin.magic
