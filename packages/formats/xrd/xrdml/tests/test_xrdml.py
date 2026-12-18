"""Tests for the PANalytical XRDML plugin."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from fixtures_gen.xrdml import build_xrdml, build_xrdml_descending
from spectra_io import FormatError, Registry
from spectra_io_animl import plugin as animl_plugin
from spectra_io_xrdml import detect, plugin

ROOT = Path(__file__).resolve().parents[5]


def _write(tmp_path, text, name="synthetic.xrdml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_single_scan_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_xrdml(scans=1)))

    assert dataset.n_points == 1301
    assert dataset.x.unit == "deg"
    assert dataset.x.label == "2Theta"
    assert dataset.x.is_increasing()
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "xrdml"
    assert dataset.provenance.spec_revision == "http://www.xrdml.com/XRDMeasurement/1.6"


def test_multiple_scans_become_multiple_signals(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_xrdml(scans=2)))

    assert len(dataset.signals) == 2
    assert [signal.name for signal in dataset.signals] == ["scan 1", "scan 2"]
    assert dataset.signals[0].n_points == 1301
    assert dataset.signals[1].n_points == 201
    assert dataset.metadata["xrdml.scans"] == 2


def test_the_document_metadata_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_xrdml(scans=2)))

    assert dataset.metadata["sample.id"] == "SYNTHETIC-XRDML"
    wavelengths = dataset.metadata["xrdml.wavelengths_angstrom"]
    assert wavelengths["kAlpha1"] == "1.5405980"
    records = dataset.metadata["xrdml.scan_records"]
    assert records[0]["mode"] == "Continuous"
    assert records[0]["scan_time_per_step"] == "0.5"
    assert records[1]["step_size"] == pytest.approx(0.02)


def test_an_explicit_position_list_is_used(tmp_path):
    listed = plugin.reader(_write(tmp_path, build_xrdml(scans=1, listed=True)))
    ranged = plugin.reader(_write(tmp_path, build_xrdml(scans=1)))

    assert listed.n_points == ranged.n_points
    assert np.allclose(listed.x.values, ranged.x.values)


def test_a_descending_scan_is_reordered(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_xrdml_descending()))

    assert dataset.x.is_increasing()
    assert dataset.metadata["x.reordered"] is True
    assert dataset.metadata["xrdml.reordered_scans"] == [0]


def test_the_document_is_recognised_by_content(tmp_path):
    head = _write(tmp_path, build_xrdml()).read_bytes()[:4096]

    assert detect(head, ".xrdml")
    assert detect(head, "")
    assert not detect(head, ".xml")


def test_a_foreign_document_is_not_claimed(tmp_path):
    head = _write(tmp_path, build_xrdml()).read_bytes()[:4096]

    assert not detect(head, ".animl")


def test_an_xrdml_document_is_not_ambiguous_with_animl(tmp_path):
    path = _write(tmp_path, build_xrdml())
    registry = Registry([plugin, animl_plugin])

    assert registry.detect(path).name == "xrdml"


def test_malformed_xml_is_rejected(tmp_path):
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, "<xrdMeasurements><scan>"))


def test_a_foreign_root_element_is_rejected(tmp_path):
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, '<?xml version="1.0"?><mzML version="1.1"/>'))


def test_a_document_without_scans_is_rejected(tmp_path):
    text = '<?xml version="1.0"?><xrdMeasurements xmlns="http://www.xrdml.com/XRDMeasurement/1.6"/>'
    with pytest.raises(FormatError) as info:
        plugin.reader(_write(tmp_path, text))

    assert "scan" in str(info.value)


def test_the_committed_fixture_matches_the_generator():
    fixture = ROOT / "tests" / "fixtures" / "xrdml" / "sample.xrdml"

    assert fixture.read_text(encoding="utf-8") == build_xrdml()
    dataset = plugin.reader(fixture)
    assert len(dataset.signals) == 2
