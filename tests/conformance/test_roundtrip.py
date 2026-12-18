"""Behaviour every plugin must share, whatever the format."""

from __future__ import annotations

import numpy as np
import pytest
from spectra_io import Dataset, FormatError, read_dataset, write_dataset


def test_single_series_round_trip(tmp_path, registry):
    x = np.linspace(400.0, 1600.0, 64)
    y = np.exp(-(((x - 1000.0) / 80.0) ** 2))
    dataset = Dataset.from_arrays(x, y, unit="cm-1")
    dataset.metadata["y.unit"] = "counts"

    path = tmp_path / "roundtrip.jdx"
    write_dataset(path, dataset, registry=registry)
    back = read_dataset(path, registry=registry)

    assert back.provenance is not None
    assert back.provenance.format_name == "jcamp-dx"
    assert np.allclose(back.x.values, x)
    assert np.allclose(back.y, y)
    assert back.x.unit == "cm-1"


def test_multi_series_round_trip(tmp_path, registry):
    x = np.linspace(0.0, 10.0, 32)
    ys = np.column_stack([x, x**2])
    dataset = Dataset.from_arrays(x, ys, unit="s")

    path = tmp_path / "multi.jdx"
    write_dataset(path, dataset, registry=registry)
    back = read_dataset(path, registry=registry)

    assert back.n_series == 2
    assert np.allclose(back.y, ys)


def test_format_is_detected_by_content(tmp_path, registry):
    x = np.linspace(0.0, 1.0, 8)
    dataset = Dataset.from_arrays(x, np.arange(8, dtype=float))

    path = tmp_path / "data.bin"
    write_dataset(path, dataset, format="jcamp-dx", registry=registry)
    back = read_dataset(path, registry=registry)
    assert back.n_points == 8


def test_axis_is_ascending_after_reading(tmp_path, registry):
    x = np.linspace(0.0, 1.0, 8)
    dataset = Dataset.from_arrays(x, np.arange(8, dtype=float))
    path = tmp_path / "axis.jdx"
    write_dataset(path, dataset, registry=registry)
    back = read_dataset(path, registry=registry)
    assert back.x.is_increasing()


def test_truncated_file_raises_format_error(tmp_path, registry):
    path = tmp_path / "broken.jdx"
    path.write_text("##TITLE=broken\n##XYDATA=XY\n1.0 2.0\n3.0\n", encoding="utf-8")
    with pytest.raises(FormatError):
        read_dataset(path, registry=registry)


def test_unknown_file_raises_unknown_format(tmp_path, registry):
    from spectra_io import UnknownFormatError

    path = tmp_path / "mystery.bin"
    path.write_bytes(b"nothing we know")
    with pytest.raises(UnknownFormatError):
        read_dataset(path, registry=registry)
