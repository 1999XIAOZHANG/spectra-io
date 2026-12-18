"""Tests for the FGI XML + HDF5 plugin."""

from __future__ import annotations

import sys

import numpy as np
import pytest
from fixtures_gen.fgi_hdf5_xml import build_fgi_pair
from spectra_io import (
    PRIORITY_VENDOR_DETECTOR,
    FormatError,
    MissingExtraError,
    Registry,
    UnknownFormatError,
    read_dataset,
)
from spectra_io_fgi_hdf5_xml import plugin, read_fgi
from spectra_io_fgi_hdf5_xml.constants import MARKERS


def test_plugin_declares_its_contract():
    assert plugin.name == "fgi-hdf5-xml"
    assert plugin.vendor == "FGI"
    assert plugin.extensions == (".xml",)
    assert plugin.priority == PRIORITY_VENDOR_DETECTOR
    assert plugin.magic == ()
    assert plugin.detector is not None


def test_detection_needs_both_markers_and_the_xml_suffix(tmp_path):
    pytest.importorskip("h5py")
    registry = Registry([plugin])
    xml_path = build_fgi_pair(tmp_path / "sample.xml", points=8, series=2)

    assert registry.detect(xml_path).name == "fgi-hdf5-xml"

    moved = tmp_path / "sample.bin"
    moved.write_bytes(xml_path.read_bytes())
    with pytest.raises(UnknownFormatError):
        registry.detect(moved)

    empty = tmp_path / "empty.xml"
    empty.write_text("<root/>", encoding="utf-8")
    assert not all(marker in empty.read_bytes() for marker in MARKERS)


def test_reader_maps_the_hdf5_payload(tmp_path):
    pytest.importorskip("h5py")
    xml_path = build_fgi_pair(tmp_path / "sample.xml", points=10, series=2)

    dataset = read_dataset(xml_path, registry=Registry([plugin]))

    assert dataset.n_points == 10
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.metadata["fgi.x_dataset"] == "wavelengths"
    assert dataset.metadata["fgi.y_dataset"] == "spectra"
    assert dataset.metadata["fgi.xml"]["metadata"]["instrument"] == "FGI synthetic"
    assert dataset.metadata["fgi.xml"]["metadata"]["sample"]["name"] == "fixture"
    assert dataset.metadata["fgi.hdf5_root_attributes"]["instrument"] == "FGI synthetic"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "fgi-hdf5-xml"
    assert any("sample.h5" in note for note in dataset.provenance.notes)


def test_descending_axis_is_reversed(tmp_path):
    pytest.importorskip("h5py")
    xml_path = build_fgi_pair(tmp_path / "descending.xml", points=8, series=1, descending=True)

    dataset = read_fgi(xml_path)

    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(400.0)
    assert dataset.x.values[-1] == pytest.approx(435.0)


def test_missing_reference_is_a_format_error(tmp_path):
    path = tmp_path / "broken.xml"
    path.write_text("<FGIMeasurement><Metadata/></FGIMeasurement>", encoding="utf-8")

    with pytest.raises(FormatError, match="DataReference"):
        read_fgi(path)


def test_missing_payload_is_a_format_error(tmp_path):
    path = tmp_path / "orphan.xml"
    path.write_text(
        '<FGIMeasurement><DataReference path="absent.h5"/></FGIMeasurement>',
        encoding="utf-8",
    )

    with pytest.raises(FormatError, match="missing"):
        read_fgi(path)


def test_wrong_root_is_a_format_error(tmp_path):
    path = tmp_path / "other.xml"
    path.write_text('<Measurement><DataReference path="x.h5"/></Measurement>', encoding="utf-8")

    with pytest.raises(FormatError, match="FGIMeasurement"):
        read_fgi(path)


def test_missing_extra_raises_missing_extra_error(tmp_path, monkeypatch):
    path = tmp_path / "sample.xml"
    path.write_text(
        '<FGIMeasurement><DataReference path="sample.h5"/></FGIMeasurement>',
        encoding="utf-8",
    )
    (tmp_path / "sample.h5").write_bytes(b"\x89HDF\r\n\x1a\n")
    monkeypatch.setitem(sys.modules, "h5py", None)

    with pytest.raises(MissingExtraError) as info:
        read_fgi(path)

    assert info.value.extra == "hdf5"
    assert info.value.package == "h5py"
    assert "spectra-io-fgi-hdf5-xml[hdf5]" in str(info.value)


def test_series_columns_are_not_identical(tmp_path):
    pytest.importorskip("h5py")
    xml_path = build_fgi_pair(tmp_path / "sample.xml", points=10, series=3)

    dataset = read_fgi(xml_path)

    assert dataset.y.shape == (10, 3)
    assert not np.allclose(dataset.y[:, 0], dataset.y[:, 2])
