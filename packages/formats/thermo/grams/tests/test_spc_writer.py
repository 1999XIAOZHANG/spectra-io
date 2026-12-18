"""Round trip tests for the Thermo GRAMS / SPC plugin."""

from __future__ import annotations

import numpy as np
from spectra_io import Dataset
from spectra_io_thermo_grams import plugin


def test_single_series_round_trip(tmp_path):
    x = np.linspace(400.0, 1800.0, 64)
    y = np.exp(-(((x - 1000.0) / 120.0) ** 2))
    original = Dataset.from_arrays(x, y, unit="cm-1")
    original.metadata["y.unit"] = "absorbance"

    path = tmp_path / "roundtrip.spc"
    plugin.writer(path, original)
    back = plugin.reader(path)

    assert back.n_points == 64
    assert np.allclose(back.x.values, x)
    assert np.allclose(back.y, y, atol=1e-6)
    assert back.x.unit == "cm-1"
    assert back.metadata["y.unit"] == "absorbance"


def test_multi_series_round_trip(tmp_path):
    x = np.linspace(0.0, 10.0, 32)
    ys = np.column_stack([x, x**2])
    original = Dataset.from_arrays(x, ys, unit="s")

    path = tmp_path / "multi.spc"
    plugin.writer(path, original)
    back = plugin.reader(path)

    assert back.n_series == 2
    assert np.allclose(back.y, ys, atol=1e-5)


def test_written_file_is_a_valid_spc(tmp_path):
    original = Dataset.from_arrays([1.0, 2.0], [3.0, 4.0])
    path = tmp_path / "simple.spc"
    plugin.writer(path, original)
    raw = path.read_bytes()
    assert raw[1] == 0x4B
    assert len(raw) > 512
