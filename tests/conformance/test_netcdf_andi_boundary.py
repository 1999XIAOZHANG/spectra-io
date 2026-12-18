"""The ANDI/MS rejection must not swallow AERONET or generic NetCDF files.

ASTM ANDI/MS exports, AERONET AOD products and generic NetCDF datasets all use
the ``.nc``/``.cdf`` suffixes. Only the first one is a known-but-rejected mass
spectrometry format, so these cases pin both sides of the boundary:

* real ANDI content keeps producing an actionable ``KnownButRejectedError``;
* AERONET products and ordinary NetCDF files keep going to the generic reader
  and never raise ``KnownButRejectedError``.

The tests only exercise detection and the public reader; the rejection
declaration and the NetCDF reader are not modified.
"""

from __future__ import annotations

import pytest
from fixtures_gen.netcdf import (
    build_netcdf_aeronet,
    build_netcdf_andi_ms,
    build_netcdf_classic,
)
from spectra_io import (
    FormatError,
    KnownButRejectedError,
    default_registry,
    read_dataset,
)
from spectra_io_netcdf.constants import HDF5_SIGNATURE


def test_andi_ms_cdf_is_rejected(tmp_path):
    path = tmp_path / "scan.cdf"
    path.write_bytes(build_netcdf_andi_ms())

    with pytest.raises(KnownButRejectedError) as info:
        default_registry().detect(path)

    assert info.value.format_name == "andi-ms-netcdf"
    assert "ANDI" in info.value.reason
    assert "mzML" in info.value.suggestion


@pytest.mark.xfail(
    strict=True,
    reason=(
        "the generic NetCDF detector claims .nc ANDI files with the same detector "
        "score as the rejection, and Registry.detect only lets a rejection win when "
        "it is strictly stronger; the reader excludes ANDI markers for .cdf only"
    ),
)
def test_andi_ms_nc_hits_the_same_rejection_path_as_cdf(tmp_path):
    """An ANDI/MS file is still ANDI/MS when a tool renames it to .nc."""
    path = tmp_path / "scan.nc"
    path.write_bytes(build_netcdf_andi_ms())

    with pytest.raises(KnownButRejectedError) as info:
        default_registry().detect(path)

    assert info.value.format_name == "andi-ms-netcdf"


@pytest.mark.parametrize("suffix", [".nc", ".cdf", ".netcdf"])
def test_generic_classic_netcdf_is_never_rejected(tmp_path, suffix):
    path = tmp_path / ("plain" + suffix)
    path.write_bytes(build_netcdf_classic(points=6, series=1))

    assert default_registry().detect(path).name == "netcdf"
    dataset = read_dataset(path, registry=default_registry())
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "netcdf"
    assert dataset.n_points == 6


def test_aeronet_nc_is_read_by_the_generic_reader(tmp_path):
    """AERONET AOD products share the .nc suffix but are not mass spectra."""
    path = tmp_path / "aeronet.lev20.nc"
    path.write_bytes(build_netcdf_aeronet())

    assert default_registry().detect(path).name == "netcdf"
    dataset = read_dataset(path, registry=default_registry())

    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "netcdf"
    assert dataset.n_points == 5
    variables = dataset.metadata["netcdf.variables"]
    assert {"AOD_440nm", "AOD_500nm", "AOD_675nm"} <= set(variables)


def test_netcdf4_nc_is_never_rejected(tmp_path):
    """NetCDF-4 is an HDF5 document; only the .nc suffix separates it."""
    path = tmp_path / "aeronet.nc"
    path.write_bytes(HDF5_SIGNATURE + b"\x00" * 512)

    assert default_registry().detect(path).name == "netcdf"


def test_nc_without_netcdf_content_is_not_labelled_andi(tmp_path):
    """The rejection needs content evidence; garbage must not become ANDI/MS."""
    path = tmp_path / "mystery.nc"
    path.write_bytes(b"not a netcdf document")

    assert default_registry().detect(path).name == "netcdf"
    with pytest.raises(FormatError):
        read_dataset(path, registry=default_registry())


def test_cdf_without_content_evidence_is_not_labelled_andi(tmp_path):
    """A .cdf file without ANDI variables stays a generic NetCDF claim."""
    path = tmp_path / "mystery.cdf"
    path.write_bytes(b"not a netcdf document")

    assert default_registry().detect(path).name == "netcdf"
    with pytest.raises(FormatError):
        read_dataset(path, registry=default_registry())
