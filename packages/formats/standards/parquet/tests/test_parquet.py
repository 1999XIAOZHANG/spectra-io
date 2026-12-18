"""Tests for the Parquet plugin."""

from __future__ import annotations

import sys

import numpy as np
import pytest
from fixtures_gen.parquet import build_parquet
from spectra_io import (
    PRIORITY_FORMAT_MAGIC,
    MissingExtraError,
    Registry,
)
from spectra_io_parquet import plugin, read_parquet
from spectra_io_parquet.constants import PARQUET_MAGIC


def test_plugin_declares_the_parquet_magic():
    assert plugin.name == "parquet"
    assert plugin.vendor == "Apache"
    assert ".parquet" in plugin.extensions
    assert plugin.magic == (PARQUET_MAGIC,)
    assert plugin.priority == PRIORITY_FORMAT_MAGIC


def test_detection_by_magic_and_suffix(tmp_path):
    registry = Registry([plugin])

    parquet = tmp_path / "mystery.bin"
    parquet.write_bytes(PARQUET_MAGIC + b"\x00" * 64)
    assert registry.detect(parquet).name == "parquet"

    # The suffix alone selects the plugin; the reader then rejects the content.
    other = tmp_path / "mystery.parquet"
    other.write_bytes(b"not parquet at all")
    assert registry.detect(other).name == "parquet"


def test_a_file_without_the_magic_is_a_format_error(tmp_path):
    pytest.importorskip("pyarrow")
    from spectra_io import FormatError

    path = tmp_path / "broken.parquet"
    path.write_bytes(b"not parquet at all")

    with pytest.raises(FormatError):
        read_parquet(path)


def test_reader_returns_a_dataset(tmp_path):
    pytest.importorskip("pyarrow")
    path = tmp_path / "spectra.parquet"
    build_parquet(path, points=8, series=2)

    dataset = read_parquet(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.metadata["parquet.x_column"] == "wavelength"
    assert dataset.metadata["parquet.series_columns"] == ["sample_1", "sample_2"]
    assert dataset.metadata["parquet.rows"] == 8
    assert not np.allclose(dataset.y[:, 0], dataset.y[:, 1])


def test_axis_column_is_found_by_name_not_position(tmp_path):
    pytest.importorskip("pyarrow")
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "reordered.parquet"
    table = pa.table(
        {
            "sample_1": pa.array([1.0, 2.0, 3.0], type=pa.float64()),
            "wavenumber": pa.array([4000.0, 3900.0, 3800.0], type=pa.float64()),
        }
    )
    pq.write_table(table, path)

    dataset = read_parquet(path)

    assert dataset.metadata["parquet.x_column"] == "wavenumber"
    assert dataset.x.is_increasing()
    assert np.allclose(dataset.x.values, [3800.0, 3900.0, 4000.0])
    assert np.allclose(dataset.y, [3.0, 2.0, 1.0])


def test_non_numeric_columns_are_ignored(tmp_path):
    pytest.importorskip("pyarrow")
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "labels.parquet"
    table = pa.table(
        {
            "wavelength": pa.array([400.0, 410.0], type=pa.float64()),
            "sample_1": pa.array([0.1, 0.2], type=pa.float64()),
            "label": pa.array(["a", "b"], type=pa.string()),
        }
    )
    pq.write_table(table, path)

    dataset = read_parquet(path)

    assert dataset.metadata["parquet.series_columns"] == ["sample_1"]
    assert dataset.n_series == 1


def test_missing_extra_raises_missing_extra_error(tmp_path, monkeypatch):
    path = tmp_path / "spectra.parquet"
    path.write_bytes(PARQUET_MAGIC + b"\x00" * 64)
    monkeypatch.setitem(sys.modules, "pyarrow", None)
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", None)

    with pytest.raises(MissingExtraError) as info:
        read_parquet(path)

    assert info.value.extra == "parquet"
    assert info.value.package == "pyarrow"
    assert "spectra-io-parquet[parquet]" in str(info.value)
