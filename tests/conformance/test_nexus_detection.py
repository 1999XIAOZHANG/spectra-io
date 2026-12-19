"""NeXus detection: the vendor detector must beat the generic HDF5 container."""

from __future__ import annotations

import sys

import pytest
from fixtures_gen.hdf5 import build_hdf5
from fixtures_gen.nexus import build_nexus, build_nexus_without_nxdata
from spectra_io import (
    PRIORITY_CONTAINER,
    PRIORITY_VENDOR_DETECTOR,
    FormatError,
    MissingExtraError,
    Registry,
)
from spectra_io_hdf5 import plugin as hdf5_plugin
from spectra_io_nexus import plugin as nexus_plugin

pytest.importorskip("h5py")


def _registry() -> Registry:
    return Registry([hdf5_plugin, nexus_plugin])


def test_the_nexus_detector_outranks_the_hdf5_container():
    assert nexus_plugin.priority == PRIORITY_VENDOR_DETECTOR
    assert hdf5_plugin.priority == PRIORITY_CONTAINER
    assert nexus_plugin.priority < hdf5_plugin.priority
    assert nexus_plugin.experimental is True


@pytest.mark.parametrize("suffix", [".h5", ".hdf5"])
def test_a_nexus_hdf5_file_is_claimed_by_nexus(tmp_path, suffix):
    path = build_nexus(tmp_path / ("sample" + suffix), points=8)

    assert _registry().detect(path).name == "nexus"


def test_a_plain_h5_file_is_claimed_by_the_generic_plugin(tmp_path):
    path = tmp_path / "plain.h5"
    build_hdf5(path, points=8, series=2)

    assert _registry().detect(path).name == "hdf5"


def test_the_nxs_suffix_is_nexus_even_without_nxdata(tmp_path):
    path = build_nexus_without_nxdata(tmp_path / "sample.nxs")

    assert _registry().detect(path).name == "nexus"
    with pytest.raises(FormatError, match="no NXdata"):
        nexus_plugin.reader(path)


def test_without_h5py_a_nxs_file_is_still_not_read_as_generic_hdf5(tmp_path, monkeypatch):
    path = build_nexus(tmp_path / "sample.nxs", points=8)
    registry = _registry()
    monkeypatch.setitem(sys.modules, "h5py", None)

    assert registry.detect(path).name == "nexus"
    with pytest.raises(MissingExtraError) as info:
        registry.detect(path).reader(path)

    assert info.value.extra == "hdf5"
    assert info.value.package == "h5py"


def test_without_h5py_an_h5_file_never_yields_generic_values(tmp_path, monkeypatch):
    """Both candidates need h5py, so no silent generic read is possible."""
    path = build_nexus(tmp_path / "sample.h5", points=8)
    registry = _registry()
    monkeypatch.setitem(sys.modules, "h5py", None)

    with pytest.raises(MissingExtraError):
        registry.detect(path).reader(path)
