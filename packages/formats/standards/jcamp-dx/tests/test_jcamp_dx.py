"""Tests for the JCAMP-DX plugin package.

The fixtures come from ``fixtures_gen.jcamp_dx`` so the package test and the
shared conformance suite read the same bytes. The synthetic samples cover the
``XY`` encoding and the Bruker NTUPLES ``(X++(R..R))`` table; the other
compressed encodings are rejected before any parsing.
"""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.jcamp_dx import (
    NTUPLES_FACTOR,
    generate_jcamp_dx,
    generate_jcamp_dx_ntuples,
    ntuples_values,
    values,
)
from spectra_io import Dataset, FormatError
from spectra_io_jcamp_dx import parse_jcamp_dx, plugin


def test_reads_the_synthetic_fixture(tmp_path):
    path = tmp_path / "sample.jdx"
    generate_jcamp_dx(path)

    dataset = plugin.reader(path)

    xs, ys = values()
    assert dataset.n_points == len(xs)
    assert dataset.n_series == 1
    assert np.allclose(dataset.x.values, xs)
    assert np.allclose(dataset.y, ys)
    assert dataset.x.unit == "cm-1"
    assert dataset.metadata["title"] == "synthetic jcamp-dx fixture"
    assert dataset.metadata["jdx.jcampdx"] == "4.24"
    assert dataset.metadata["jdx.xypoints"] == ["(1-256)"]


def test_round_trip_keeps_the_axis_and_every_series(tmp_path):
    x = np.arange(8, dtype=np.float64) * 2.5
    y = np.column_stack([x * 0.5, -x])
    dataset = Dataset.from_arrays(x, y, unit="nm")
    dataset.metadata["title"] = "two series"
    dataset.metadata["y.unit"] = "absorbance"

    path = tmp_path / "out.jdx"
    plugin.writer(path, dataset)
    back = plugin.reader(path)

    assert back.n_points == 8
    assert back.n_series == 2
    assert np.allclose(back.x.values, x)
    assert np.allclose(back.to_2d(), y)
    assert back.x.unit == "nm"
    assert back.metadata["title"] == "two series"
    assert back.metadata["y.unit"] == "absorbance"
    assert back.metadata["datatype"] == "UV/VIS SPECTRUM"
    assert back.metadata["jdx.xypoints"] == ["(1-8)", "(9-16)"]


def test_datatype_comes_from_metadata_when_present(tmp_path):
    dataset = Dataset.from_arrays(
        np.arange(4, dtype=np.float64), np.arange(4, dtype=np.float64), unit="cm-1"
    )
    dataset.metadata["datatype"] = "RAMAN SPECTRUM"

    path = tmp_path / "raman.jdx"
    plugin.writer(path, dataset)
    back = plugin.reader(path)

    assert back.metadata["datatype"] == "RAMAN SPECTRUM"


def test_datatype_falls_back_to_infrared_for_unknown_axes(tmp_path):
    dataset = Dataset.from_arrays(np.arange(4, dtype=np.float64), np.arange(4, dtype=np.float64))

    path = tmp_path / "unknown.jdx"
    plugin.writer(path, dataset)
    back = plugin.reader(path)

    assert back.metadata["datatype"] == "INFRARED SPECTRUM"


def test_the_written_file_matches_the_plugin_magic(tmp_path):
    dataset = Dataset.from_arrays(np.arange(4, dtype=np.float64), np.arange(4, dtype=np.float64))

    path = tmp_path / "out.jdx"
    plugin.writer(path, dataset)

    assert plugin.matches_magic(path.read_bytes()[:64])


def test_each_xy_block_becomes_one_series():
    text = "\n".join(
        [
            "##TITLE=two blocks",
            "##XYDATA=XY",
            "1 10",
            "2 20",
            "##XYDATA=XY",
            "1 11",
            "2 21",
            "##END",
        ]
    )

    dataset = parse_jcamp_dx(text)

    assert dataset.n_points == 2
    assert dataset.n_series == 2
    assert np.allclose(dataset.x.values, [1.0, 2.0])
    assert np.allclose(dataset.to_2d(), [[10.0, 11.0], [20.0, 21.0]])


def test_the_factor_and_offset_records_are_applied():
    text = "\n".join(
        [
            "##TITLE=scaled",
            "##XFACTOR=2",
            "##XOFFSET=100",
            "##YFACTOR=-1",
            "##YOFFSET=5",
            "##XYDATA=XY",
            "1 1",
            "2 2",
            "##END",
        ]
    )

    dataset = parse_jcamp_dx(text)

    assert np.allclose(dataset.x.values, [102.0, 104.0])
    assert np.allclose(dataset.y, [4.0, 3.0])
    assert "jdx.xypoints" not in dataset.metadata


@pytest.mark.parametrize("encoding", ["XYM", "(X++(Y..Y))"])
def test_compressed_blocks_are_rejected(encoding):
    text = f"##TITLE=compressed\n##XYDATA={encoding}\n1 2\n"

    with pytest.raises(FormatError) as excinfo:
        parse_jcamp_dx(text)

    assert excinfo.value.format_name == "jcamp-dx"


def test_a_file_without_an_xy_block_is_rejected():
    with pytest.raises(FormatError, match="no ##XYDATA block"):
        parse_jcamp_dx("##TITLE=header only\n##XUNITS=nm\n##END\n")


def test_an_odd_number_of_values_is_rejected():
    with pytest.raises(FormatError, match="odd number"):
        parse_jcamp_dx("##TITLE=odd\n##XYDATA=XY\n1 2 3\n")


def test_blocks_with_different_lengths_are_rejected():
    text = "\n".join(["##XYDATA=XY", "1 2", "3 4", "##XYDATA=XY", "1 2", "##END"])

    with pytest.raises(FormatError, match="different lengths"):
        parse_jcamp_dx(text)


def test_a_non_numeric_value_is_rejected():
    with pytest.raises(FormatError, match="as a number"):
        parse_jcamp_dx("##TITLE=bad\n##XYDATA=XY\n1 abc\n")


def test_ntuples_pages_become_one_series_each(tmp_path):
    path = tmp_path / "ntuples.dx"
    generate_jcamp_dx_ntuples(path)

    dataset = plugin.reader(path)

    indices, real, imaginary = ntuples_values()
    signal = dataset.signals[0]
    assert signal.dims == ("x", "series")
    assert signal.n_points == len(indices)
    assert signal.n_series == 2
    assert np.allclose(signal.x.values, np.asarray(indices) * NTUPLES_FACTOR)
    assert np.allclose(signal.to_2d(), np.column_stack([real, imaginary]))
    assert signal.x.unit == "HZ"
    assert dataset.metadata["y.unit"] == "ARBITRARY UNITS"
    assert dataset.metadata["jdx.series"] == ["SPECTRUM/REAL", "SPECTRUM/IMAG"]
    assert dataset.metadata["jdx.symbols"] == ["X", "R", "I"]
    assert dataset.metadata["datatype"] == "NMR SPECTRUM"
    assert dataset.metadata["title"] == "synthetic ntuples fixture"


def test_ntuples_squeezed_values_are_absolute_and_differences_relative():
    text = _ntuples(["5FJK", "2CJK"], dim=6)

    dataset = parse_jcamp_dx(text)

    assert np.allclose(dataset.y, [6.0, 7.0, 9.0, 3.0, 4.0, 6.0])
    assert np.allclose(dataset.x.values, [5.0, 4.0, 3.0, 2.0, 1.0, 0.0])


def test_ntuples_accepts_an_increasing_x_column():
    text = _ntuples(["0AKJK", "3FJK"], dim=6, factor=1, first_x=0)

    dataset = parse_jcamp_dx(text)

    assert np.allclose(dataset.x.values, [0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
    assert np.allclose(dataset.y, [1.0, 3.0, 4.0, 6.0, 7.0, 9.0])


def test_ntuples_rejects_an_unsupported_data_table_form():
    text = "##TITLE=x\n##DATA TABLE= (XY..XY), XYDATA\n1 2\n"

    with pytest.raises(FormatError, match="line 2.*not supported"):
        parse_jcamp_dx(text)


def test_ntuples_rejects_dup_compression():
    text = _ntuples(["5FJT", "3CJ"], dim=6)

    with pytest.raises(FormatError, match="line 11.*DUP"):
        parse_jcamp_dx(text)


def test_ntuples_rejects_a_character_it_cannot_decode():
    text = _ntuples(["5FJ!", "3CJ"], dim=6)

    with pytest.raises(FormatError, match="line 11.*unexpected character"):
        parse_jcamp_dx(text)


def test_ntuples_rejects_a_line_that_disagrees_with_the_x_column():
    text = _ntuples(["5F", "2FJJ"], dim=3)

    with pytest.raises(FormatError, match="line 11.*1 values but the X column implies 3"):
        parse_jcamp_dx(text)


def test_ntuples_rejects_a_page_that_disagrees_with_var_dim():
    text = _ntuples(["0AKJK", "3FJK"], dim=3)

    with pytest.raises(FormatError, match="holds 6 values but VAR_DIM says 3"):
        parse_jcamp_dx(text)


def _ntuples(
    data: list[str],
    *,
    dim: int,
    factor: float = 1.0,
    first_x: float = 5.0,
) -> str:
    """A minimal one page NTUPLES file; ``data`` holds the encoded lines."""
    return "\n".join(
        [
            "##TITLE=inline ntuples",
            "##NTUPLES= NMR SPECTRUM",
            "##VAR_NAME= FREQUENCY, SPECTRUM/REAL",
            "##SYMBOL= X, R",
            f"##VAR_DIM= {dim}, {dim}",
            "##UNITS= HZ, ARBITRARY UNITS",
            f"##FACTOR= {factor}, 1",
            f"##FIRST= {first_x}, 1",
            "##PAGE= N=1",
            "##DATA TABLE= (X++(R..R)), XYDATA",
            *data,
            "##END NTUPLES= NMR SPECTRUM",
            "##END=",
        ]
    )
