"""Tests for the generic HDF5 plugin."""

from __future__ import annotations

import sys

import numpy as np
import pytest
from fixtures_gen.hdf5 import build_hdf5
from spectra_io import (
    PRIORITY_CONTAINER,
    MissingExtraError,
    Registry,
    UnknownFormatError,
)
from spectra_io_hdf5 import has_hdf5_signature, plugin, read_hdf5
from spectra_io_hdf5.constants import HDF5_SIGNATURE


def test_plugin_declares_the_container_contract():
    assert plugin.name == "hdf5"
    assert plugin.vendor == "HDF Group"
    assert ".h5" in plugin.extensions
    assert plugin.priority == PRIORITY_CONTAINER
    # The HDF5 signature is a container fact, so it must not be a format magic.
    assert plugin.magic == ()
    assert plugin.detector is not None


def test_signature_is_found_at_offset_zero_and_512():
    assert has_hdf5_signature(HDF5_SIGNATURE + b"\x00" * 8)
    assert has_hdf5_signature(b"\x00" * 512 + HDF5_SIGNATURE)
    assert not has_hdf5_signature(b"\x00" * 512)
    assert not has_hdf5_signature(b"")


def test_detection_needs_the_signature_or_the_suffix(tmp_path):
    registry = Registry([plugin])
    payload = HDF5_SIGNATURE + b"\x00" * 1024

    # A container signature with an unrelated suffix must not be claimed.
    with_block = tmp_path / "sample.bin"
    with_block.write_bytes(payload)
    with pytest.raises(UnknownFormatError):
        registry.detect(with_block)

    # A .h5 name is enough evidence to select the plugin; the reader then
    # rejects the content.
    empty = tmp_path / "sample.h5"
    empty.write_bytes(b"\x00" * 1024)
    assert registry.detect(empty).name == "hdf5"

    user_block = tmp_path / "userblock.h5"
    user_block.write_bytes(b"\x00" * 512 + payload)
    assert registry.detect(user_block).name == "hdf5"


def test_a_file_without_a_superblock_is_a_format_error(tmp_path):
    pytest.importorskip("h5py")
    from spectra_io import FormatError

    path = tmp_path / "broken.h5"
    path.write_bytes(b"\x00" * 1024)

    with pytest.raises(FormatError):
        read_hdf5(path)


def test_reader_returns_a_dataset(tmp_path):
    pytest.importorskip("h5py")
    path = tmp_path / "spectra.h5"
    build_hdf5(path, points=8, series=2)

    dataset = read_hdf5(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.metadata["hdf5.x_dataset"] == "wavelength"
    assert dataset.metadata["hdf5.y_dataset"] == "spectra"
    assert dataset.metadata["hdf5.root_attributes"]["title"] == "synthetic HDF5 spectrum"
    assert dataset.x.is_increasing()
    assert not np.allclose(dataset.y[:, 0], dataset.y[:, 1])


def test_reader_flips_a_descending_axis(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "descending.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("wavenumber", data=np.linspace(4000.0, 400.0, 8))
        handle.create_dataset("spectra", data=np.arange(16.0).reshape(8, 2))

    dataset = read_hdf5(path)

    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == 400.0


def test_reader_falls_back_to_an_index_axis(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "noaxis.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("measurement", data=np.arange(24.0).reshape(6, 4))

    dataset = read_hdf5(path)

    assert dataset.n_points == 6
    assert dataset.n_series == 4
    assert np.allclose(dataset.x.values, np.arange(6, dtype=np.float64))


def test_missing_extra_raises_missing_extra_error(tmp_path, monkeypatch):
    path = tmp_path / "spectra.h5"
    path.write_bytes(HDF5_SIGNATURE + b"\x00" * 64)
    monkeypatch.setitem(sys.modules, "h5py", None)

    with pytest.raises(MissingExtraError) as info:
        read_hdf5(path)

    assert info.value.extra == "hdf5"
    assert info.value.package == "h5py"
    assert "spectra-io-hdf5[hdf5]" in str(info.value)
