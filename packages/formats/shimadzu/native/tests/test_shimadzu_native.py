"""Tests for the Shimadzu native ``.spc`` plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.shimadzu_native import build_flat, build_ole
from spectra_io import FormatError
from spectra_io_shimadzu_native import plugin, read_shimadzu_spectrum


def test_flat_record(tmp_path):
    path = tmp_path / "uv.spc"
    path.write_bytes(build_flat(points=16))

    dataset = read_shimadzu_spectrum(path)

    assert dataset.n_points == 16
    assert dataset.metadata["shimadzu.container"] == "flat"
    assert dataset.metadata["shimadzu.mode_code"] == 1
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(190.0)
    assert dataset.x.values[-1] == pytest.approx(1100.0)
    assert dataset.primary.name == "absorbance"


def test_ole2_document_sorts_a_descending_axis(tmp_path):
    path = tmp_path / "uv.spc"
    path.write_bytes(build_ole(datasets=1, points=16))

    dataset = read_shimadzu_spectrum(path)

    assert dataset.n_points == 16
    assert dataset.metadata["shimadzu.container"] == "ole2"
    assert dataset.metadata["shimadzu.measuring_mode"] == "absorbance"
    assert dataset.metadata["shimadzu.dataset_names"] == ["RawData"]
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(950.0)
    assert dataset.x.values[-1] == pytest.approx(1100.0)


def test_ole2_multi_dataset_document(tmp_path):
    path = tmp_path / "series.spc"
    path.write_bytes(build_ole(datasets=3, points=8))

    dataset = read_shimadzu_spectrum(path)

    assert dataset.n_series == 3
    assert dataset.metadata["shimadzu.datasets"] == 3


def test_detector_rejects_galactic_and_other_suffixes():
    assert plugin.detector is not None
    assert plugin.detector(build_flat(), ".spc")
    # A Galactic SPC carries its version byte at offset 1.
    galactic = bytearray(build_flat())
    galactic[1] = 0x4B
    assert not plugin.detector(bytes(galactic), ".spc")
    assert not plugin.detector(build_flat(), ".bin")
    # OLE2 alone is not enough: the suffix has to be .spc.
    assert plugin.detector(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512, ".spc")
    assert not plugin.detector(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512, ".kin")


def test_truncated_payload_raises(tmp_path):
    path = tmp_path / "broken.spc"
    path.write_bytes(build_flat(points=16)[:-8])

    with pytest.raises(FormatError):
        read_shimadzu_spectrum(path)


def test_values_are_float64(tmp_path):
    path = tmp_path / "uv.spc"
    path.write_bytes(build_flat(points=8))

    dataset = read_shimadzu_spectrum(path)

    assert dataset.y.dtype == np.float64
