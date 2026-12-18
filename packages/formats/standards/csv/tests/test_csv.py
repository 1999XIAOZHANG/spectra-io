"""Tests for the CSV/TSV table plugin."""

from __future__ import annotations

import numpy as np
from spectra_io import Dataset
from spectra_io_csv import plugin, read_table, render_table, write_table


def test_reads_a_two_column_table(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text("x,y\n1.0,10.0\n2.0,20.0\n3.0,30.0\n", encoding="utf-8")

    dataset = read_table(path)

    assert dataset.n_points == 3
    assert dataset.n_series == 1
    assert dataset.x.values.tolist() == [1.0, 2.0, 3.0]
    assert dataset.y.tolist() == [10.0, 20.0, 30.0]


def test_reads_several_series(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text("x,y0,y1\n1.0,10.0,11.0\n2.0,20.0,21.0\n", encoding="utf-8")

    dataset = read_table(path)

    assert dataset.n_series == 2
    assert dataset.y.shape == (2, 2)


def test_reads_a_tab_separated_table(tmp_path):
    path = tmp_path / "table.tsv"
    path.write_text("wavenumber\tintensity\n400\t1\n500\t2\n", encoding="utf-8")

    dataset = read_table(path)

    assert dataset.x.unit == "wavenumber"
    assert dataset.x.values.tolist() == [400.0, 500.0]


def test_round_trip_through_the_table_format(tmp_path):
    original = Dataset.from_arrays(
        [1.0, 2.0, 3.0],
        [10.0, 20.0, 30.0],
        unit="cm-1",
    )
    path = tmp_path / "roundtrip.csv"
    write_table(path, original)

    back = read_table(path)

    assert np.allclose(back.x.values, original.x.values)
    assert np.allclose(back.y, original.y)


def test_render_uses_a_header_row():
    original = Dataset.from_arrays([1.0, 2.0], [[1.0, 2.0], [3.0, 4.0]])
    text = render_table(original)
    assert text.splitlines()[0] == "x,y0,y1"
    assert len(text.splitlines()) == 3


def test_empty_table_is_rejected(tmp_path):
    from spectra_io import FormatError

    path = tmp_path / "empty.csv"
    path.write_text("\n", encoding="utf-8")
    try:
        plugin.reader(path)
    except FormatError:
        pass
    else:
        raise AssertionError("expected a FormatError")
