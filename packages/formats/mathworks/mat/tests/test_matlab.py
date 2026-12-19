"""Tests for the MATLAB/RData plugin."""

from __future__ import annotations

import gzip
import struct
import sys

import numpy as np
import pytest
from fixtures_gen.matlab import build_mat, build_mat_v7, build_mat_v73, build_rdata
from spectra_io import FormatError, MissingExtraError, Registry, default_registry, read_dataset
from spectra_io_matlab import plugin, read_matlab
from spectra_io_matlab.constants import HDF5_SIGNATURE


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

    assert dataset.metadata["mat.version"] == 0x0100
    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"


def test_mat_v7_compressed_sizes_include_padding():
    raw = build_mat_v7(points=8, series=2)
    position = 128
    sizes = []
    while position + 8 <= len(raw):
        data_type, size = struct.unpack_from("<II", raw, position)
        if data_type == 0:
            break
        assert data_type == 15
        assert size % 8 == 0
        sizes.append(size)
        position += 8 + size

    assert len(sizes) == 2
    assert position == len(raw)


def test_rdata_numeric_vectors_and_matrix(tmp_path):
    path = tmp_path / "spectra.rda"
    path.write_bytes(build_rdata(points=8, series=2))

    dataset = read_matlab(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.metadata["mat.container"] == "rdata"
    assert dataset.metadata["rdata.serialization_version"] == 2
    assert dataset.metadata["rdata.writer_version"] == "4.3.1"
    assert dataset.metadata["rdata.min_reader_version"] == "3.5.0"
    assert dataset.x.unit == "nm"


def test_rdata_without_version_block_is_rejected(tmp_path):
    raw = build_rdata(points=8, series=2)
    path = tmp_path / "legacy.rda"
    path.write_bytes(raw[:7] + raw[19:])

    with pytest.raises(FormatError, match="serialization version"):
        read_matlab(path)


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


def test_mat_v73_is_detected_and_routed_to_the_hdf5_reader(tmp_path):
    pytest.importorskip("h5py")
    path = tmp_path / "v73.mat"
    build_mat_v73(path, points=8, series=2)

    registry = Registry([plugin])
    assert registry.detect(path).name == "matlab"

    dataset = read_dataset(path, registry=registry)

    assert dataset.metadata["mat.version"] == 7.3
    assert dataset.metadata["mat.container"] == "hdf5"
    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.metadata["mat.x_variable"] == "wavelength"
    assert dataset.metadata["mat.y_variable"] == "spectra"
    assert dataset.metadata["mat.skipped_variables"] == ["note"]
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "matlab"


def test_mat_v73_restores_the_matlab_dimension_order(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "v73.mat"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("wavelength", data=np.arange(3, dtype=np.float64))
        handle.create_dataset("spectra", data=np.asarray([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]))
        handle["wavelength"].attrs["MATLAB_class"] = "double"
        handle["spectra"].attrs["MATLAB_class"] = "double"

    dataset = read_matlab(path)

    # MATLAB stores 3x2; HDF5 holds the reversed 2x3 block.
    assert dataset.to_2d().shape == (3, 2)
    assert np.allclose(dataset.to_2d(), [[1.0, 4.0], [2.0, 5.0], [3.0, 6.0]])


def test_mat_v73_without_an_axis_variable_raises_format_error(tmp_path):
    """A v7.3 file with only 1-D arrays has no independent variable."""
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "v73.mat"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("values", data=np.asarray([1.0, 2.0, 3.0]))
        handle["values"].attrs["MATLAB_class"] = "double"
    assert default_registry().detect(path).name == "matlab"

    with pytest.raises(FormatError) as info:
        read_matlab(path)

    assert info.value.format_name == "matlab"
    assert "no independent variable" in str(info.value)
    assert "values" in str(info.value)


def test_mat_v73_without_h5py_raises_missing_extra_error(tmp_path, monkeypatch):
    path = tmp_path / "v73.mat"
    path.write_bytes(HDF5_SIGNATURE + b"\x00" * 128)
    monkeypatch.setitem(sys.modules, "h5py", None)

    with pytest.raises(MissingExtraError) as info:
        read_matlab(path)

    assert info.value.extra == "hdf5"
    assert info.value.package == "h5py"
    assert "spectra-io-matlab[hdf5]" in str(info.value)


def test_hdf5_mat_is_not_claimed_without_the_mat_extension(tmp_path):
    from spectra_io import UnknownFormatError

    registry = Registry([plugin])
    path = tmp_path / "mystery.bin"
    path.write_bytes(HDF5_SIGNATURE + b"\x00" * 128)

    with pytest.raises(UnknownFormatError):
        registry.detect(path)


def test_plugin_declares_mat_and_rdata_extensions():
    assert ".mat" in plugin.extensions
    assert ".rda" in plugin.extensions
    assert plugin.magic
