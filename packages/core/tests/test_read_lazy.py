"""Tests for the explicit ``read_dataset(lazy=True)`` contract."""

from __future__ import annotations

import numpy as np
import pytest
from spectra_io import (
    LAZY_ACTIVE,
    LAZY_REASON,
    LAZY_REQUESTED,
    Axis,
    Dataset,
    FormatError,
    FormatPlugin,
    LazyArray,
    Provenance,
    Registry,
    Signal,
    open_memmap,
    read_dataset,
)


def _eager_dataset(values: np.ndarray) -> Dataset:
    signal = Signal(
        values=values,
        dims=("x",),
        coords={"x": Axis(np.arange(values.size, dtype=np.float64))},
    )
    return Dataset(
        signals=(signal,),
        provenance=Provenance(format_name="fake", producer="tests", notes=("fake",)),
    )


def _lazy_dataset(values: np.ndarray) -> Dataset:
    signal = Signal(
        values=values,
        dims=("x",),
        coords={"x": Axis(np.arange(values.size, dtype=np.float64))},
    )
    return Dataset(
        signals=(signal,),
        provenance=Provenance(format_name="fake", producer="tests", notes=("fake",)),
    )


def _plugin(tmp_path, *, lazy_reader) -> tuple[FormatPlugin, object]:
    path = tmp_path / "data.bin"
    np.arange(16, dtype="<f8").tofile(path)

    def reader(_path):
        return _eager_dataset(np.arange(16, dtype=np.float64))

    plugin = FormatPlugin(
        name="fake",
        vendor="tests",
        extensions=(".bin",),
        reader=reader,
        lazy_reader=lazy_reader,
    )
    return plugin, path


def _map_view(path):
    def lazy_reader(read_path):
        return _lazy_dataset(open_memmap(read_path, dtype="f8", shape=(16,)))

    return lazy_reader


def test_the_default_read_is_eager(tmp_path):
    plugin, path = _plugin(tmp_path, lazy_reader=_map_view(tmp_path))
    registry = Registry([plugin])

    dataset = read_dataset(path, format="fake", registry=registry)

    assert dataset.is_lazy is False
    assert type(dataset.primary.values) is np.ndarray


def test_lazy_true_uses_the_plugin_lazy_reader(tmp_path):
    plugin, path = _plugin(tmp_path, lazy_reader=_map_view(tmp_path))
    registry = Registry([plugin])

    dataset = read_dataset(path, format="fake", registry=registry, lazy=True)

    assert dataset.is_lazy is True
    assert isinstance(dataset.primary.values, np.memmap)
    assert LAZY_REASON not in dataset.metadata


def test_a_plugin_without_a_lazy_reader_reports_the_fallback(tmp_path):
    plugin, path = _plugin(tmp_path, lazy_reader=None)
    registry = Registry([plugin])

    dataset = read_dataset(path, format="fake", registry=registry, lazy=True)

    assert dataset.is_lazy is False
    assert dataset.metadata[LAZY_REQUESTED] is True
    assert dataset.metadata[LAZY_ACTIVE] is False
    assert "no lazy reader" in dataset.metadata[LAZY_REASON]


def test_a_lazy_reader_that_falls_back_keeps_its_own_reason(tmp_path):
    def lazy_reader(_path):
        dataset = _eager_dataset(np.arange(16, dtype=np.float64))
        dataset.metadata[LAZY_REASON] = "the payload is chunked"
        return dataset

    plugin, path = _plugin(tmp_path, lazy_reader=lazy_reader)
    registry = Registry([plugin])

    dataset = read_dataset(path, format="fake", registry=registry, lazy=True)

    assert dataset.is_lazy is False
    assert dataset.metadata[LAZY_REASON] == "the payload is chunked"


def test_load_matches_the_eager_read_value_for_value(tmp_path):
    plugin, path = _plugin(tmp_path, lazy_reader=_map_view(tmp_path))
    registry = Registry([plugin])

    lazy_dataset = read_dataset(path, format="fake", registry=registry, lazy=True)
    eager_dataset = read_dataset(path, format="fake", registry=registry)
    loaded = lazy_dataset.load()

    assert loaded.is_lazy is False
    assert np.array_equal(loaded.primary.values, eager_dataset.primary.values)
    assert loaded.metadata == eager_dataset.metadata
    assert loaded.provenance == eager_dataset.provenance


def test_a_truncated_lazy_payload_fails_at_read_time(tmp_path):
    def lazy_reader(read_path):
        return _lazy_dataset(open_memmap(read_path, dtype="f8", shape=(1024,)))

    plugin, path = _plugin(tmp_path, lazy_reader=lazy_reader)
    registry = Registry([plugin])

    with pytest.raises(FormatError):
        read_dataset(path, format="fake", registry=registry, lazy=True)


def test_band_reads_one_axis_slice():
    values = np.arange(2 * 3 * 4, dtype=np.float64).reshape(2, 3, 4)
    signal = Signal(
        values=values,
        dims=("row", "col", "x"),
        coords={
            "row": Axis(np.arange(2.0)),
            "col": Axis(np.arange(3.0)),
            "x": Axis(np.arange(4.0)),
        },
        axis_dim="x",
    )

    band = signal.band(2)

    assert band.shape == (2, 3)
    assert band.dtype == np.float64
    assert np.array_equal(band, values[:, :, 2])


def test_a_float32_lazy_array_stays_mapped_and_converts_per_slice(tmp_path):
    path = tmp_path / "cube.bin"
    np.arange(12, dtype="<f4").tofile(path)

    view = open_memmap(path, dtype="f4", shape=(3, 4))
    values = LazyArray(view)
    signal = Signal(
        values=values,
        dims=("x", "series"),
        coords={"x": Axis(np.arange(3.0)), "series": Axis(np.arange(4.0))},
    )

    assert signal.is_lazy is True
    assert signal.values.dtype == np.float64
    assert signal.values.shape == (3, 4)
    assert np.array_equal(signal.values[:, 2], np.asarray(view[:, 2], dtype=np.float64))

    loaded = signal.load()
    assert loaded.is_lazy is False
    assert np.array_equal(loaded.values, np.asarray(view, dtype=np.float64))


def test_a_lazy_array_needs_a_memory_map():
    with pytest.raises(FormatError):
        LazyArray(np.arange(4.0))
