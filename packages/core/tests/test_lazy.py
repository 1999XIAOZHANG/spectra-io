"""Tests for the memory-mapped (lazy) core support."""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest
from spectra_io import (
    Axis,
    Dataset,
    FormatError,
    MemmapSpec,
    Signal,
    materialize,
    open_memmap,
)


def _write_f64(path, values) -> None:
    np.asarray(values, dtype="<f8").tofile(path)


def _signal(values: np.ndarray, *, size: int | None = None) -> Signal:
    points = values.shape[-1] if size is None else size
    return Signal(
        values=values,
        dims=("x",),
        coords={"x": Axis(np.arange(points, dtype=np.float64))},
        role="sample",
    )


def test_a_float64_view_stays_lazy(tmp_path):
    path = tmp_path / "data.bin"
    _write_f64(path, np.arange(1024))

    view = open_memmap(path, dtype="f8", shape=(1024,))
    signal = _signal(view)

    assert np.shares_memory(signal.values, view)
    assert signal.is_lazy is True
    assert signal.values.dtype == np.float64
    assert np.array_equal(signal.values, view)


def test_load_copies_the_view_into_memory(tmp_path):
    path = tmp_path / "data.bin"
    _write_f64(path, np.arange(256))

    signal = _signal(open_memmap(path, dtype="f8", shape=(256,)))
    loaded = signal.load()

    assert loaded.is_lazy is False
    assert np.shares_memory(loaded.values, signal.values) is False
    assert np.array_equal(loaded.values, signal.values)


def test_an_ordinary_signal_is_returned_unchanged():
    signal = _signal(np.arange(8, dtype=np.float64))

    assert signal.is_lazy is False
    assert signal.load() is signal


def test_a_non_float64_view_is_converted_and_not_claimed_as_lazy(tmp_path):
    path = tmp_path / "data.bin"
    np.arange(16, dtype="<f4").tofile(path)

    signal = _signal(open_memmap(path, dtype="f4", shape=(16,)))

    assert signal.values.dtype == np.float64
    assert signal.is_lazy is False


def test_a_dataset_loads_every_signal(tmp_path):
    path = tmp_path / "data.bin"
    _write_f64(path, np.arange(64))

    first = _signal(open_memmap(path, dtype="f8", shape=(64,)))
    second = _signal(np.arange(64, dtype=np.float64))
    dataset = Dataset(signals=(first, second))

    assert dataset.is_lazy is True
    loaded = dataset.load()

    assert loaded.is_lazy is False
    assert loaded.primary_index == dataset.primary_index
    assert np.array_equal(loaded.signals[0].values, first.values)
    assert np.array_equal(loaded.signals[1].values, second.values)


def test_a_loaded_dataset_is_returned_unchanged():
    dataset = Dataset(x=Axis(np.arange(4.0)), y=np.arange(4.0))

    assert dataset.is_lazy is False
    assert dataset.load() is dataset


def test_slicing_a_view_does_not_materialize_the_payload(tmp_path):
    path = tmp_path / "big.bin"
    _write_f64(path, np.arange(1024 * 1024))  # 8 MiB on disk

    view = open_memmap(path, dtype="f8", shape=(1024 * 1024,))
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        window = np.array(view[:1024])
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert window.size == 1024
    assert peak < 512 * 1024, f"slicing a view allocated {peak} bytes"


def test_materialize_returns_plain_float64_storage(tmp_path):
    path = tmp_path / "data.bin"
    np.arange(32, dtype="<f4").tofile(path)
    view = open_memmap(path, dtype="f4", shape=(32,))

    loaded = materialize(view)

    assert type(loaded) is np.ndarray
    assert loaded.dtype == np.float64
    assert np.array_equal(loaded, view.astype(np.float64))


def test_a_truncated_payload_is_rejected_before_mapping(tmp_path):
    path = tmp_path / "short.bin"
    _write_f64(path, np.arange(8))

    with pytest.raises(FormatError, match="holds 64 bytes"):
        open_memmap(path, dtype="f8", shape=(1024,))


def test_a_view_can_start_at_an_offset(tmp_path):
    path = tmp_path / "offset.bin"
    np.concatenate([np.zeros(4), np.arange(8)]).astype("<f8").tofile(path)

    view = open_memmap(path, dtype="f8", shape=(8,), offset=32)

    assert np.array_equal(view, np.arange(8))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"shape": ()},
        {"shape": (0,)},
        {"shape": (4,), "offset": -1},
        {"shape": (4,), "order": "A"},
        {"shape": (4,), "dtype": "not-a-dtype"},
    ],
)
def test_an_invalid_spec_is_rejected(tmp_path, kwargs):
    path = tmp_path / "data.bin"
    _write_f64(path, np.arange(16))
    arguments = {"dtype": "f8", "shape": (4,), **kwargs}

    with pytest.raises(FormatError):
        MemmapSpec(path=path, **arguments)


def test_dimension_checks_still_apply_to_a_lazy_signal(tmp_path):
    path = tmp_path / "data.bin"
    _write_f64(path, np.arange(64))
    view = open_memmap(path, dtype="f8", shape=(64,))

    with pytest.raises(FormatError, match="coordinate 'x' has 8 values"):
        Signal(values=view, dims=("x",), coords={"x": Axis(np.arange(8.0))})


def test_nbytes_follows_the_shape(tmp_path):
    path = tmp_path / "data.bin"
    _write_f64(path, np.zeros(24))

    spec = MemmapSpec(path=path, dtype="f8", shape=(2, 3, 4))

    assert spec.nbytes == 2 * 3 * 4 * 8


def test_reading_a_file_still_returns_loaded_data(tmp_path):
    """The reader path must not become lazy by accident."""
    from fixtures_gen.envi_cube import build_cube
    from spectra_io import Registry, read_dataset
    from spectra_io_envi_cube import plugin

    payload, header = build_cube(samples=8, lines=4, bands=4, data_type=4)
    path = tmp_path / "cube.dat"
    path.write_bytes(payload)
    path.with_suffix(".hdr").write_text(header, encoding="utf-8")

    dataset = read_dataset(path, registry=Registry([plugin]))

    assert dataset.is_lazy is False
    assert type(dataset.primary.values) is np.ndarray
