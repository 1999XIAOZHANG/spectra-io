"""Tests for the Allotrope Data Format (ADF) plugin."""

from __future__ import annotations

import sys

import numpy as np
import pytest
from fixtures_gen.allotrope_adf import build_adf
from spectra_io import (
    PRIORITY_VENDOR_DETECTOR,
    FormatError,
    MissingExtraError,
    Registry,
    UnknownFormatError,
    read_dataset,
)
from spectra_io_allotrope_adf import has_hdf5_signature, plugin, read_adf


def test_plugin_declares_its_contract():
    assert plugin.name == "allotrope-adf"
    assert plugin.vendor == "Allotrope Foundation"
    assert plugin.extensions == (".adf",)
    assert plugin.priority == PRIORITY_VENDOR_DETECTOR
    assert plugin.magic == ()
    assert plugin.detector is not None


def test_detection_needs_the_adf_suffix_and_the_hdf5_superblock(tmp_path):
    pytest.importorskip("h5py")
    registry = Registry([plugin])
    path = build_adf(tmp_path / "sample.adf", points=8)

    assert registry.detect(path).name == "allotrope-adf"

    moved = tmp_path / "sample.h5"
    moved.write_bytes(path.read_bytes())
    with pytest.raises(UnknownFormatError):
        registry.detect(moved)

    empty = tmp_path / "empty.adf"
    empty.write_bytes(b"\x00" * 512)
    assert plugin.detector is not None
    assert plugin.detector(empty.read_bytes(), ".adf") is False
    with pytest.raises(FormatError):
        read_adf(empty)


def test_signature_helper_accepts_a_user_block():
    from spectra_io_allotrope_adf.constants import HDF5_SIGNATURE

    assert has_hdf5_signature(HDF5_SIGNATURE + b"\x00" * 8)
    assert has_hdf5_signature(b"\x00" * 512 + HDF5_SIGNATURE)
    assert not has_hdf5_signature(b"\x00" * 512)


def test_reader_returns_one_signal_per_measure(tmp_path):
    pytest.importorskip("h5py")
    path = build_adf(tmp_path / "sample.adf", points=10, series=2)

    dataset = read_dataset(path, registry=Registry([plugin]))

    assert len(dataset.signals) == 2
    assert dataset.n_points == 10
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.metadata["adf.rdf_decoded"] is False
    assert dataset.metadata["adf.cubes"][0]["id"] == "cube-absorbance"
    assert dataset.metadata["adf.cubes"][0]["attributes"]["title"] == ("synthetic absorbance cube")
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "allotrope-adf"


def test_one_dimensional_cube_uses_its_scale(tmp_path):
    pytest.importorskip("h5py")
    path = build_adf(tmp_path / "sample.adf", points=8)

    dataset = read_adf(path)

    time_signal = dataset.signals[1]
    assert time_signal.dims == ("x",)
    assert time_signal.x.unit == "s"
    assert time_signal.n_points == 8
    assert dataset.metadata["adf.cubes"][1]["measures"][0]["id"] == "intensity"


def test_missing_group_is_a_format_error(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "incomplete.adf"
    with h5py.File(path, "w") as handle:
        handle.create_group("data-cubes")

    with pytest.raises(FormatError, match="missing group"):
        read_adf(path)


def test_cube_without_measures_is_a_format_error(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "empty-cube.adf"
    with h5py.File(path, "w") as handle:
        cube = handle.create_group("data-cubes").create_group("cube")
        cube.create_group("measures")
        cube.create_group("scales")
        handle.create_group("data-description")
        handle.create_group("data-package")
        handle.create_group("named-graphs")

    with pytest.raises(FormatError, match="no numeric measure"):
        read_adf(path)


def test_two_dimensional_measure_is_split_into_series(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "series.adf"
    with h5py.File(path, "w") as handle:
        cube = handle.create_group("data-cubes").create_group("cube")
        cube.create_group("measures").create_dataset("values", data=np.arange(12.0).reshape(6, 2))
        cube.create_group("scales").create_dataset("wavelength", data=np.arange(6.0))
        handle.create_group("data-description")
        handle.create_group("data-package")
        handle.create_group("named-graphs")

    dataset = read_adf(path)

    assert dataset.n_points == 6
    assert dataset.n_series == 2
    assert dataset.y.shape == (6, 2)


def test_missing_extra_raises_missing_extra_error(tmp_path, monkeypatch):
    from spectra_io_allotrope_adf.constants import HDF5_SIGNATURE

    path = tmp_path / "sample.adf"
    path.write_bytes(HDF5_SIGNATURE + b"\x00" * 1024)
    monkeypatch.setitem(sys.modules, "h5py", None)

    with pytest.raises(MissingExtraError) as info:
        read_adf(path)

    assert info.value.extra == "hdf5"
    assert info.value.package == "h5py"
    assert "spectra-io-allotrope-adf[hdf5]" in str(info.value)
