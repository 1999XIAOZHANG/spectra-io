"""The LabSpec variants must not steal each other's files or other XML formats."""

from __future__ import annotations

import pytest
from fixtures_gen.horiba_l6m import build_l6m
from fixtures_gen.horiba_labspec import build_l6s, build_labspec, build_labspec_xml
from fixtures_gen.spectral_table import build_table
from fixtures_gen.xrdml import build_xrdml
from spectra_io import FormatError, Registry, read_dataset
from spectra_io_horiba_l6m import plugin as l6m_plugin
from spectra_io_horiba_labspec import plugin as labspec_plugin
from spectra_io_spectral_table import plugin as table_plugin
from spectra_io_xrdml import plugin as xrdml_plugin


def _registry():
    return Registry([labspec_plugin, l6m_plugin, table_plugin, xrdml_plugin])


def test_a_l6m_map_stays_with_the_map_plugin(tmp_path):
    path = tmp_path / "map.l6m"
    path.write_bytes(build_l6m(points=8, spectra=4, x_points=2, y_points=2))

    registry = _registry()
    assert registry.detect(path).name == "horiba-l6m"
    assert read_dataset(path, registry=registry).provenance.format_name == "horiba-l6m"


def test_a_l6s_spectrum_goes_to_the_labspec_plugin(tmp_path):
    path = tmp_path / "spectrum.l6s"
    path.write_bytes(build_l6s(points=10))

    registry = _registry()
    assert registry.detect(path).name == "horiba-labspec"
    assert read_dataset(path, registry=registry).n_points == 10


def test_the_labspec_xml_export_wins_over_the_generic_xml_plugins(tmp_path):
    path = tmp_path / "export.xml"
    path.write_text(build_labspec_xml(points=8), encoding="utf-8")

    registry = _registry()
    assert registry.detect(path).name == "horiba-labspec"
    assert read_dataset(path, registry=registry).metadata["labspec.layout"] == "xml"


def test_an_xrdml_document_is_not_claimed_by_labspec(tmp_path):
    path = tmp_path / "scan.xrdml"
    path.write_text(build_xrdml(), encoding="utf-8")

    registry = Registry([labspec_plugin, xrdml_plugin])
    assert not labspec_plugin.detector(path.read_bytes()[:4096], ".xrdml")
    assert registry.detect(path).name == "xrdml"


def test_a_generic_xml_document_is_not_detected_as_labspec(tmp_path):
    path = tmp_path / "generic.xml"
    path.write_text("<root><child>1</child></root>", encoding="utf-8")

    assert not labspec_plugin.detector(path.read_bytes(), ".xml")
    with pytest.raises(FormatError, match="LSX_Matrix"):
        read_dataset(path, registry=Registry([labspec_plugin]))


def test_the_text_export_still_beats_the_generic_table(tmp_path):
    path = tmp_path / "export.txt"
    path.write_text(build_labspec(n_points=8), encoding="utf-8")

    registry = _registry()
    assert registry.detect(path).name == "horiba-labspec"


def test_a_generic_table_is_not_detected_as_labspec(tmp_path):
    path = tmp_path / "table.txt"
    path.write_text(build_table(), encoding="utf-8")

    assert not labspec_plugin.detector(path.read_bytes(), ".txt")
    with pytest.raises(FormatError):
        read_dataset(path, registry=Registry([labspec_plugin]))
