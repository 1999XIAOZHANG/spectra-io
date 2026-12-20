"""Tests for the memory-mapped HDF5 read path."""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest
from fixtures_gen.hdf5 import build_hdf5
from spectra_io import (
    LAZY_REASON,
    FormatError,
    Registry,
    read_dataset,
)
from spectra_io_hdf5 import plugin


@pytest.fixture
def h5py():
    return pytest.importorskip("h5py")


def _registry() -> Registry:
    return Registry([plugin])


def test_a_contiguous_float64_block_stays_mapped(tmp_path, h5py):
    path = build_hdf5(tmp_path / "frames.h5", points=1024, series=64)

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is True
    assert isinstance(dataset.primary.values, np.memmap)
    assert dataset.primary.values.dtype == np.float64
    assert dataset.primary.values.shape == (1024, 64)
    assert LAZY_REASON not in dataset.metadata


def test_the_lazy_peak_is_bounded_by_the_file_size(tmp_path, h5py):
    path = build_hdf5(tmp_path / "frames.h5", points=1024, series=64)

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
    path = build_hdf5(tmp_path / "frames.h5", points=64, series=8)

    lazy_dataset = read_dataset(path, registry=_registry(), lazy=True)
    eager_dataset = read_dataset(path, registry=_registry())
    loaded = lazy_dataset.load()

    assert np.array_equal(loaded.y, eager_dataset.y)
    assert loaded.metadata == eager_dataset.metadata
    assert loaded.provenance == eager_dataset.provenance
    assert loaded.z is None


def test_a_chunked_and_compressed_block_falls_back_with_a_reason(tmp_path, h5py):
    path = tmp_path / "chunked.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("wavelength", data=np.linspace(400.0, 500.0, 128))
        handle.create_dataset(
            "spectra",
            data=np.random.default_rng(0).random((128, 8)),
            chunks=(32, 8),
            compression="gzip",
        )

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is False
    assert "chunked" in dataset.metadata[LAZY_REASON]
    assert "memmap" in dataset.metadata[LAZY_REASON]
    assert np.array_equal(
        dataset.y,
        read_dataset(path, registry=_registry()).y,
    )


def test_a_float32_block_falls_back_with_a_reason(tmp_path, h5py):
    path = tmp_path / "float32.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("wavelength", data=np.linspace(400.0, 500.0, 64))
        handle.create_dataset("spectra", data=np.arange(64 * 8, dtype="f4").reshape(64, 8))

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is False
    assert "float32" in dataset.metadata[LAZY_REASON]


def test_a_descending_axis_stays_mapped(tmp_path, h5py):
    path = tmp_path / "descending.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("wavenumber", data=np.linspace(4000.0, 400.0, 128))
        handle.create_dataset("spectra", data=np.arange(128 * 4, dtype=np.float64).reshape(128, 4))

    lazy_dataset = read_dataset(path, registry=_registry(), lazy=True)
    eager_dataset = read_dataset(path, registry=_registry())

    assert lazy_dataset.is_lazy is True
    assert lazy_dataset.x.is_increasing()
    assert np.array_equal(lazy_dataset.load().y, eager_dataset.y)


def test_a_single_vector_stays_mapped(tmp_path, h5py):
    path = tmp_path / "vector.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("wavelength", data=np.linspace(400.0, 500.0, 64))
        handle.create_dataset("counts", data=np.arange(64, dtype=np.float64))

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is True
    assert isinstance(dataset.primary.values, np.memmap)


def test_several_vectors_report_why_they_are_stacked(tmp_path, h5py):
    path = tmp_path / "vectors.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("wavelength", data=np.linspace(400.0, 500.0, 32))
        handle.create_dataset("a", data=np.arange(32, dtype=np.float64))
        handle.create_dataset("b", data=np.arange(32, dtype=np.float64) * 2)

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is False
    assert "column_stack" in dataset.metadata[LAZY_REASON]


def test_a_truncated_file_fails_during_the_read(tmp_path, h5py):
    path = build_hdf5(tmp_path / "truncated.h5", points=1024, series=64)
    payload = path.read_bytes()
    path.write_bytes(payload[: len(payload) // 2])

    with pytest.raises(FormatError):
        read_dataset(path, registry=_registry(), lazy=True)


def test_reading_through_the_plugin_lazy_reader_is_explicit(tmp_path, h5py):
    from spectra_io_hdf5 import read_hdf5_lazy

    path = build_hdf5(tmp_path / "frames.h5", points=32, series=4)
    dataset = read_hdf5_lazy(path)

    assert dataset.is_lazy is True
    assert isinstance(dataset.primary.values, np.memmap)
