"""Tests for the Horiba LabSpec plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.horiba_labspec import (
    L6_MAGIC,
    _intensity,
    _l6_block,
    build_l6s,
    build_labspec,
    build_labspec_series,
    build_labspec_xml,
)
from spectra_io import FormatError
from spectra_io_horiba_labspec import plugin, read_labspec
from spectra_io_horiba_labspec.reader import parse_l6s, parse_labspec_xml


def test_reads_a_two_column_export(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.x.unit == "cm-1"
    assert dataset.metadata["labspec.layout"] == "two_column"


def test_reads_a_series_row_export(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec_series(n_points=8, n_spectra=3), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_series == 3
    assert dataset.y.shape == (8, 3)
    assert dataset.metadata["labspec.layout"] == "series_rows"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096])


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_labspec(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 320.0) < 8.0


def test_l6s_single_spectrum_is_read(tmp_path):
    path = tmp_path / "single.l6s"
    path.write_bytes(build_l6s(points=24, unit="cm-1"))

    dataset = read_labspec(path)

    assert dataset.n_points == 24
    assert dataset.n_series == 1
    assert dataset.metadata["labspec.layout"] == "single_spectrum"
    assert dataset.metadata["labspec.container"] == "labspec6_binary"
    assert dataset.metadata["labspec.warnings"] == ["horiba_labspec6_binary_experimental"]
    assert dataset.x.unit == "cm-1"


def test_l6s_compressed_container_is_named_and_rejected(tmp_path):
    path = tmp_path / "compressed.l6s"
    path.write_bytes(build_l6s(points=12, flags=0x01))

    with pytest.raises(FormatError, match="compressed"):
        read_labspec(path)


def test_l6s_byte_shuffled_container_is_rejected(tmp_path):
    path = tmp_path / "shuffled.l6s"
    path.write_bytes(build_l6s(points=12, flags=0x04))

    with pytest.raises(FormatError, match="byte-shuffled"):
        read_labspec(path)


def test_l6s_with_more_than_one_spectrum_is_rejected(tmp_path):
    points = 12
    data = bytearray(L6_MAGIC + b"\x00" * 40)
    data += _l6_block("Spectr", "cm-1", [float(value) for value in range(points)])
    data += _l6_block("Intens", "counts", _intensity(points) * 2)
    path = tmp_path / "series.l6s"
    path.write_bytes(bytes(data))

    with pytest.raises(FormatError, match="holds one spectrum"):
        parse_l6s(bytes(data))


def test_l6s_descending_axis_is_reversed(tmp_path):
    path = tmp_path / "descending.l6s"
    path.write_bytes(build_l6s(points=8, start=1000.0, step=-2.0))

    dataset = read_labspec(path)

    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(986.0)


def test_xml_single_spectrum_is_read(tmp_path):
    path = tmp_path / "export.xml"
    path.write_text(build_labspec_xml(points=16), encoding="utf-8")

    dataset = read_labspec(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.metadata["labspec.layout"] == "xml"
    assert dataset.metadata["labspec.xml.title"] == "synthetic export"
    assert dataset.metadata["labspec.xml.measurement_type"] == "Raman"
    assert dataset.metadata["labspec.xml.signal_type"] == "Raman Shift"
    assert dataset.metadata["labspec.xml.experimental_setup.Laser (nm)"] == "532.04"
    assert dataset.x.unit == "cm-1"


def test_xml_map_rows_keep_file_order_and_navigation(tmp_path):
    path = tmp_path / "map.xml"
    path.write_text(
        build_labspec_xml(points=10, rows=4, nav1=(0.0, 1.0), nav2=(10.0, 11.0)),
        encoding="utf-8",
    )

    dataset = read_labspec(path)

    assert dataset.y.shape == (10, 4)
    navigation = dataset.metadata["labspec.xml.navigation"]
    assert navigation["nav1"]["values"] == [0.0, 1.0]
    assert navigation["nav2"]["unit"] == "um"
    assert dataset.metadata["labspec.xml.navigation_matches_rows"] is True


def test_xml_descending_axis_is_reversed(tmp_path):
    path = tmp_path / "descending.xml"
    path.write_text(
        build_labspec_xml(points=8, start=1000.0, step=-1.0), encoding="utf-8"
    )

    dataset = read_labspec(path)

    assert dataset.x.is_increasing()
    assert dataset.metadata["x.reversed"] is True


def test_xml_without_a_matrix_is_rejected(tmp_path):
    path = tmp_path / "empty.xml"
    path.write_text("<LSX_Document><LSX_Tree /></LSX_Document>", encoding="utf-8")

    with pytest.raises(FormatError, match="LSX_Matrix"):
        parse_labspec_xml(path.read_text(encoding="utf-8"))


def test_xml_row_length_must_match_the_axis(tmp_path):
    text = build_labspec_xml(points=8).replace("<LSX_Row Size=\"8\">", "<LSX_Row Size=\"7\">")
    row_values = " ".join(["1.0"] * 7)
    text = text.replace(
        " ".join(f"{value:.6f}" for value in _intensity(8)),
        row_values,
    )

    with pytest.raises(FormatError, match="row 0 holds 7 values"):
        parse_labspec_xml(text)


def test_xml_non_numeric_row_is_rejected(tmp_path):
    text = build_labspec_xml(points=4).replace(
        " ".join(f"{value:.6f}" for value in _intensity(4)), "not numbers"
    )

    with pytest.raises(FormatError, match="non-numeric"):
        parse_labspec_xml(text)


def test_detector_separates_l6s_l6m_and_xml(tmp_path):
    assert plugin.detector is not None
    assert plugin.detector(build_l6s(points=8), ".l6s")
    assert not plugin.detector(build_l6s(points=8), ".l6m")
    assert not plugin.detector(build_l6s(points=8), "")
    assert plugin.detector(build_labspec_xml(points=8).encode(), ".xml")
    assert not plugin.detector(b"<LSX_Document />", ".txt")
    assert not plugin.detector(b"<root><child /></root>", ".xml")
    assert plugin.detector(build_labspec().encode(), ".txt")


def test_a_l6m_map_is_not_read_by_this_plugin(tmp_path):
    path = tmp_path / "map.l6m"
    path.write_bytes(L6_MAGIC + b"\x00" * 32)

    with pytest.raises(FormatError, match="horiba-l6m"):
        read_labspec(path)
