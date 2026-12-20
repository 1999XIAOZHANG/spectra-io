"""Tests for the memory-mapped ENVI band view."""

from __future__ import annotations

import sys
import tracemalloc

import numpy as np
import pytest
from fixtures_gen.envi_cube import build_cube, build_lan
from spectra_io import LAZY_REASON, FormatError, LazyArray, Registry, read_dataset
from spectra_io_envi_cube import plugin


def _write_cube(tmp_path, *, suffix=".dat", **kwargs):
    payload, header = build_cube(**kwargs)
    path = tmp_path / f"cube{suffix}"
    path.write_bytes(payload)
    path.with_suffix(".hdr").write_text(header, encoding="utf-8", newline="\n")
    return path


def _registry() -> Registry:
    return Registry([plugin])


@pytest.mark.parametrize("interleave", ["bsq", "bil", "bip"])
def test_every_interleave_reads_lazily(tmp_path, interleave):
    path = _write_cube(tmp_path, samples=16, lines=12, bands=8, interleave=interleave)

    lazy_dataset = read_dataset(path, registry=_registry(), lazy=True)
    eager_dataset = read_dataset(path, registry=_registry())

    assert lazy_dataset.is_lazy is True
    assert isinstance(lazy_dataset.primary.values, LazyArray)
    assert np.array_equal(lazy_dataset.load().primary.values, eager_dataset.primary.values)
    assert lazy_dataset.load().metadata == eager_dataset.metadata
    assert lazy_dataset.load().provenance == eager_dataset.provenance


def test_one_band_is_one_slice_of_the_mapped_cube(tmp_path):
    path = _write_cube(tmp_path, samples=16, lines=12, bands=8)
    dataset = read_dataset(path, registry=_registry(), lazy=True)

    band = dataset.primary.band(3)

    assert band.shape == (12, 16)
    assert band.dtype == np.float64
    assert band[0, 0] == (0 * 13 + 0 * 7 + 3 * 3) % 251


def test_a_32_mib_cube_is_read_without_materializing_it(tmp_path):
    samples = lines = 256
    bands = 128
    path = _write_cube(
        tmp_path, samples=samples, lines=lines, bands=bands, data_type=4
    )
    assert path.stat().st_size == bands * lines * samples * 4

    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        dataset = read_dataset(path, registry=_registry(), lazy=True)
        read_peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        band = dataset.primary.band(7)
        band_peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    band_bytes = lines * samples * 8
    assert dataset.is_lazy is True
    assert read_peak <= 2 * 1024 * 1024, f"read allocated {read_peak} bytes"
    assert band_peak <= band_bytes + 2 * 1024 * 1024, f"band allocated {band_peak} bytes"
    assert band.shape == (lines, samples)
    assert band[0, 0] == (0 * 13 + 0 * 7 + 7 * 3) % 251
    assert band[-1, -1] == ((lines - 1) * 13 + (samples - 1) * 7 + 7 * 3) % 251


def test_a_descending_wavelength_axis_stays_mapped(tmp_path):
    path = _write_cube(
        tmp_path,
        samples=8,
        lines=4,
        bands=6,
        wavelengths=[500.0 - 10.0 * index for index in range(6)],
    )

    lazy_dataset = read_dataset(path, registry=_registry(), lazy=True)
    eager_dataset = read_dataset(path, registry=_registry())

    assert lazy_dataset.is_lazy is True
    assert lazy_dataset.x.is_increasing()
    assert lazy_dataset.metadata["x.reversed"] is True
    assert np.array_equal(lazy_dataset.load().primary.values, eager_dataset.primary.values)
    assert np.array_equal(lazy_dataset.primary.band(0), eager_dataset.primary.band(0))


def test_an_unsigned_integer_cube_maps_per_slice(tmp_path):
    path = _write_cube(tmp_path, samples=8, lines=4, bands=6, data_type=12)

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is True
    assert dataset.primary.band(2).dtype == np.float64


@pytest.mark.skipif(sys.byteorder != "little", reason="big-endian host")
def test_a_big_endian_payload_is_loaded_with_a_reason(tmp_path):
    path = _write_cube(tmp_path, samples=8, lines=4, bands=6, byte_order=1)

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is False
    assert "not native" in dataset.metadata[LAZY_REASON]


def test_a_truncated_payload_fails_during_the_read(tmp_path):
    payload, header = build_cube(samples=256, lines=256, bands=128, data_type=4)
    path = tmp_path / "short.dat"
    path.write_bytes(payload[:1024])
    path.with_suffix(".hdr").write_text(header, encoding="utf-8", newline="\n")

    with pytest.raises(FormatError):
        read_dataset(path, registry=_registry(), lazy=True)


def test_erdas_lan_stays_eager_and_says_so(tmp_path):
    path = tmp_path / "image.lan"
    path.write_bytes(build_lan(rows=8, cols=8, bands=4))

    dataset = read_dataset(path, registry=_registry(), lazy=True)

    assert dataset.is_lazy is False
    assert "LAN" in dataset.metadata[LAZY_REASON]


def test_a_band_index_outside_the_cube_is_rejected(tmp_path):
    path = _write_cube(tmp_path, samples=8, lines=4, bands=6)
    dataset = read_dataset(path, registry=_registry(), lazy=True)

    with pytest.raises(IndexError):
        dataset.primary.band(6)
