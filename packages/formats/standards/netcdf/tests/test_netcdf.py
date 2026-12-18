"""Tests for the NetCDF classic and NetCDF-4 plugin."""

from __future__ import annotations

import sys

import numpy as np
import pytest
from fixtures_gen.netcdf import build_netcdf_classic, build_netcdf_nc4
from spectra_io import (
    PRIORITY_FORMAT_MAGIC,
    MissingExtraError,
    Registry,
    UnknownFormatError,
)
from spectra_io_netcdf import plugin, read_netcdf
from spectra_io_netcdf.constants import HDF5_SIGNATURE


def test_plugin_declares_the_classic_magic():
    assert plugin.name == "netcdf"
    assert plugin.vendor == "Vendor-neutral"
    assert {".nc", ".nc4", ".cdf"} <= set(plugin.extensions)
    assert plugin.magic == (b"CDF\x01", b"CDF\x02", b"CDF\x05")
    assert plugin.priority == PRIORITY_FORMAT_MAGIC


@pytest.mark.parametrize("version", [1, 2, 5])
def test_classic_versions_are_parsed(tmp_path, version):
    path = tmp_path / f"sample-v{version}.nc"
    path.write_bytes(build_netcdf_classic(version=version, points=8, series=2))

    dataset = read_netcdf(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.metadata["netcdf.container"] == "classic"
    assert dataset.metadata["netcdf.numrecs"] == 2
    assert dataset.metadata["netcdf.dimensions"]["wavelength"] == 8
    assert dataset.metadata["netcdf.y_variable"] == "spectra"
    assert dataset.metadata["netcdf.global_attributes"]["title"] == "synthetic NetCDF spectrum"
    # The unlimited dimension has no coordinate variable, so no series axis is
    # invented on the caller's behalf.
    assert dataset.z is None


def test_classic_record_variable_is_read_per_record(tmp_path):
    from fixtures_gen.netcdf import _spectra

    path = tmp_path / "sample.nc"
    path.write_bytes(build_netcdf_classic(version=1, points=8, series=3))

    dataset = read_netcdf(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 3
    # The generator stores (series, wavelength); the reader must transpose and
    # keep the records in order.
    assert np.allclose(dataset.to_2d(), _spectra(points=8, series=3).T)


def test_classic_file_is_detected_by_content(tmp_path):
    registry = Registry([plugin])
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_netcdf_classic(points=6, series=1))

    assert registry.detect(path).name == "netcdf"


def test_netcdf4_is_detected_by_container_and_suffix(tmp_path):
    registry = Registry([plugin])
    netcdf4 = tmp_path / "sample.nc4"
    netcdf4.write_bytes(HDF5_SIGNATURE + b"\x00" * 1024)
    assert registry.detect(netcdf4).name == "netcdf"

    without_suffix = tmp_path / "sample.bin"
    without_suffix.write_bytes(HDF5_SIGNATURE + b"\x00" * 1024)
    with pytest.raises(UnknownFormatError):
        registry.detect(without_suffix)


def test_netcdf4_does_not_steal_a_plain_hdf5_file(tmp_path):
    from spectra_io_hdf5 import plugin as hdf5_plugin

    registry = Registry([plugin, hdf5_plugin])
    path = tmp_path / "sample.h5"
    path.write_bytes(HDF5_SIGNATURE + b"\x00" * 1024)

    assert registry.detect(path).name == "hdf5"


def test_netcdf4_file_is_read_with_dimension_scales(tmp_path):
    pytest.importorskip("h5py")
    path = tmp_path / "sample.nc4"
    build_netcdf_nc4(path, points=8, series=2)

    dataset = read_netcdf(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.metadata["netcdf.container"] == "netcdf4"
    assert dataset.x.unit == "nm"
    assert dataset.metadata["netcdf.global_attributes"]["title"] == "synthetic NetCDF-4 spectrum"
    assert dataset.z is not None
    assert np.allclose(dataset.z.values, np.arange(2, dtype=np.float64))


def test_missing_extra_raises_missing_extra_error(tmp_path, monkeypatch):
    path = tmp_path / "sample.nc4"
    path.write_bytes(HDF5_SIGNATURE + b"\x00" * 64)
    monkeypatch.setitem(sys.modules, "h5py", None)

    with pytest.raises(MissingExtraError) as info:
        read_netcdf(path)

    assert info.value.extra == "nc4"
    assert info.value.package == "h5py"
    assert "spectra-io-netcdf[nc4]" in str(info.value)


def test_a_non_netcdf_file_is_rejected(tmp_path):
    from spectra_io import FormatError

    path = tmp_path / "sample.nc"
    path.write_bytes(b"not a netcdf file at all")

    with pytest.raises(FormatError):
        read_netcdf(path)
