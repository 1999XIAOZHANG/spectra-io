"""Tests for the CSV/TSV table plugin."""

from __future__ import annotations

import numpy as np
import pytest
from spectra_io import Dataset, FormatError, read_dataset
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
    path = tmp_path / "empty.csv"
    path.write_text("\n", encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)


def test_a_headerless_table_keeps_its_first_data_row(tmp_path):
    path = tmp_path / "noheader.csv"
    path.write_text("400,0.1\n401,0.2\n402,0.3\n", encoding="utf-8")

    dataset = read_table(path)

    assert dataset.n_points == 3
    assert dataset.to_2d()[0].tolist() == [400.0, 0.1]


def test_leading_comments_are_skipped_and_counted(tmp_path):
    path = tmp_path / "preamble.csv"
    path.write_text(
        "# exported by the instrument\n; 2026-01-01\nWavenumber,Absorbance\n4000,0.1\n4001,0.2\n",
        encoding="utf-8",
    )

    dataset = read_table(path)

    assert dataset.x.values.tolist() == [4000.0, 4001.0]
    assert dataset.metadata["csv.skipped_lines"] == 2
    assert dataset.metadata["csv.comment_lines"] == 2
    assert dataset.metadata["csv.header_line"] == 3


def test_a_header_with_units_is_not_split_on_whitespace(tmp_path):
    path = tmp_path / "unit-header.csv"
    path.write_text(
        "Wavenumber (cm-1), Absorbance (AU)\n4000,0.1\n4001,0.2\n",
        encoding="utf-8",
    )

    dataset = read_table(path)

    assert dataset.metadata["csv.delimiter"] == ","
    assert dataset.x.unit == "cm-1"
    assert dataset.x.values.tolist() == [4000.0, 4001.0]


def test_quoted_thousands_are_read_as_one_number(tmp_path):
    path = tmp_path / "quoted-thousands.csv"
    path.write_text('x,y\n1,"1,234.5"\n2,"2,000"\n', encoding="utf-8")

    dataset = read_table(path)

    assert dataset.y.tolist() == [1234.5, 2000.0]


def test_a_decimal_comma_file_is_read_with_the_semicolon_delimiter(tmp_path):
    path = tmp_path / "decimal-comma.csv"
    path.write_text(
        "Wavenumber;Absorbance\n4000;1.234,5\n4001;0,25\n",
        encoding="utf-8",
    )

    dataset = read_table(path)

    assert dataset.metadata["csv.delimiter"] == ";"
    assert dataset.y.tolist() == [1234.5, 0.25]


def test_an_unquoted_thousands_separator_is_ambiguous(tmp_path):
    path = tmp_path / "ambiguous.csv"
    path.write_text("Wavenumber,Absorbance\n4000,1,234.5\n", encoding="utf-8")

    with pytest.raises(FormatError, match="line 2"):
        read_table(path)


def test_an_unquoted_thousands_group_is_ambiguous_even_when_the_width_matches(tmp_path):
    path = tmp_path / "ambiguous-width.csv"
    path.write_text("x,a,b\n1,234.5,7\n", encoding="utf-8")

    with pytest.raises(FormatError, match="line 2"):
        read_table(path)


def test_two_integer_columns_with_a_thousands_like_pair_are_not_ambiguous(tmp_path):
    path = tmp_path / "integer-pair.csv"
    path.write_text("index,count\n1,234\n2,345\n", encoding="utf-8")

    dataset = read_table(path)

    assert dataset.n_points == 2
    assert dataset.n_series == 2
    assert dataset.to_2d().tolist() == [[1.0, 234.0], [2.0, 345.0]]


def test_a_headerless_integer_pair_is_not_ambiguous(tmp_path):
    path = tmp_path / "integer-pair-noheader.csv"
    path.write_text("1,234\n5,678\n", encoding="utf-8")

    dataset = read_table(path)

    assert dataset.n_points == 2
    assert dataset.to_2d().tolist() == [[1.0, 234.0], [5.0, 678.0]]


def test_a_decimal_after_the_comma_is_not_a_thousands_group(tmp_path):
    path = tmp_path / "decimal-pair.csv"
    path.write_text("x,y\n20.95,114.7\n", encoding="utf-8")

    dataset = read_table(path)

    assert dataset.x.values.tolist() == [20.95]
    assert dataset.y.tolist() == [114.7]


def test_a_row_with_the_wrong_width_reports_its_physical_line(tmp_path):
    path = tmp_path / "ragged.csv"
    path.write_text("# preamble\nx,y\n1,2\n3\n", encoding="utf-8")

    with pytest.raises(FormatError, match="line 4"):
        read_table(path)


def test_a_utf8_bom_is_stripped(tmp_path):
    path = tmp_path / "bom.csv"
    path.write_bytes(b"\xef\xbb\xbfx,y\n1,2\n3,4\n")

    dataset = read_table(path)

    assert dataset.metadata["csv.columns"] == ["x", "y"]
    assert dataset.x.values.tolist() == [1.0, 3.0]
    assert dataset.y.tolist() == [2.0, 4.0]


def test_the_default_route_matches_an_explicit_csv_read(tmp_path):
    path = tmp_path / "plain.txt"
    path.write_text("400 0.1\n401 0.2\n", encoding="utf-8")

    default = read_dataset(path)
    explicit = read_dataset(path, format="csv")

    assert default.provenance is not None
    assert default.provenance.format_name == "csv"
    assert np.allclose(default.x.values, explicit.x.values)
    assert np.allclose(default.y, explicit.y)
