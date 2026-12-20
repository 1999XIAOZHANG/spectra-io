"""Tests for the memory-mapped NeXus read path."""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest
from fixtures_gen.nexus import (
    build_nexus_2d,
    build_nexus_descending,
    build_nexus_multiple_entries,
)
from spectra_io import LAZY_REASON, FormatError, Registry, read_dataset
from spectra_io_hdf5 import plugin as hdf5_plugin
from spectra_io_nexus import plugin


@pytest.fixture
def h5py():
    return pytest.importorskip("h5py")


def _registry() -> Registry:
    return Registry([hdf5_plugin, plugin])


def test_a_contiguous_signal_block_stays_mapped(tmp_path, h5py):
    path = build_nexus_2d(tmp_path / "map.nxs", points=512, series=8)

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is True
    assert isinstance(dataset.primary.values, np.memmap)
    assert LAZY_REASON not in dataset.metadata


def test_the_lazy_peak_is_bounded_by_the_file_size(tmp_path, h5py):
    path = build_nexus_2d(tmp_path / "map.nxs", points=4096, series=16)

    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        dataset = read_dataset(path, registry=_registry(), lazy=True)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert dataset.is_lazy is True
    assert peak <= path.stat().st_size + 1024 * 1024, f"read allocated {peak} bytes"


def test_load_matches_the_eager_read(tmp_path, h5py):
    path = build_nexus_2d(tmp_path / "map.nxs", points=64, series=4)

    lazy_dataset = read_dataset(path, registry=_registry(), lazy=True)
    eager_dataset = read_dataset(path, registry=_registry())
    loaded = lazy_dataset.load()

    assert np.array_equal(loaded.primary.values, eager_dataset.primary.values)
    assert loaded.metadata == eager_dataset.metadata
    assert loaded.provenance == eager_dataset.provenance


def test_a_descending_axis_stays_mapped(tmp_path, h5py):
    path = build_nexus_descending(tmp_path / "descending.nxs", points=64, series=4)

    lazy_dataset = read_dataset(path, registry=_registry(), lazy=True)
    eager_dataset = read_dataset(path, registry=_registry())

    assert lazy_dataset.is_lazy is True
    assert lazy_dataset.x.is_increasing()
    assert np.array_equal(lazy_dataset.load().primary.values, eager_dataset.primary.values)


def test_every_entry_is_mapped(tmp_path, h5py):
    path = build_nexus_multiple_entries(tmp_path / "entries.nxs", points=32)

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert len(dataset.signals) == 2
    assert all(signal.is_lazy for signal in dataset.signals)


def test_a_chunked_signal_falls_back_with_a_reason(tmp_path, h5py):
    path = tmp_path / "chunked.nxs"
    with h5py.File(path, "w") as handle:
        entry = handle.create_group("entry")
        entry.attrs["NX_class"] = "NXentry"
        data = entry.create_group("data")
        data.attrs["NX_class"] = "NXdata"
        data.attrs["signal"] = "counts"
        data.attrs["axes"] = ["energy"]
        data.create_dataset("energy", data=np.linspace(700.0, 710.0, 128))
        data.create_dataset(
            "counts",
            data=np.arange(128 * 4, dtype=np.float64).reshape(128, 4),
            chunks=(32, 4),
            compression="gzip",
        )

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is False
    assert "chunked" in dataset.metadata[LAZY_REASON]
    assert np.array_equal(dataset.y, read_dataset(path, registry=_registry()).y)


def test_a_truncated_file_fails_during_the_read(tmp_path, h5py):
    path = build_nexus_2d(tmp_path / "truncated.nxs", points=1024, series=16)
    payload = path.read_bytes()
    path.write_bytes(payload[: len(payload) // 2])

    with pytest.raises(FormatError):
        read_dataset(path, registry=_registry(), lazy=True)
