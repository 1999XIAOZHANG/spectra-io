"""Tests for the JCAMP-DX plugin package.

The fixtures come from ``fixtures_gen.jcamp_dx`` so the package test and the
shared conformance suite read the same bytes. The synthetic samples only cover
the ``XY`` encoding; the compressed encodings are rejected before any parsing.
"""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.jcamp_dx import generate_jcamp_dx, values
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
    dataset = Dataset.from_arrays(
        np.arange(4, dtype=np.float64), np.arange(4, dtype=np.float64)
    )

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
