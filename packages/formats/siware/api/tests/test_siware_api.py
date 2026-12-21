"""Tests for the Si-Ware / Spectro API plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.siware_api import build_siware_api_csv, build_siware_api_json
from fixtures_gen.siware_neospectra_axis import generate_siware_neospectra_axis
from spectra_io import FormatError, read_dataset
from spectra_io_siware_api import plugin


def test_reads_a_json_measurement(tmp_path):
    path = tmp_path / "measurement.json"
    path.write_text(build_siware_api_json(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.x.unit == "nm"
    assert dataset.metadata["siware.variant"] == "api-json"
    assert dataset.metadata["instrument.model"] == "NeoSpectra"
    assert dataset.metadata["target.protein"] == 12.4


def test_reads_the_companion_csv_stream(tmp_path):
    path = tmp_path / "stream.csv"
    path.write_text(build_siware_api_csv(n_points=12), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 12
    assert dataset.metadata["siware.variant"] == "api-csv-stream"


def test_read_dataset_routes_the_companion_csv_to_this_plugin(tmp_path):
    path = tmp_path / "stream.csv"
    path.write_text(build_siware_api_csv(n_points=12), encoding="utf-8")

    dataset = read_dataset(path)

    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "siware-api"


def test_a_neospectra_axis_export_is_left_to_the_neospectra_plugin(tmp_path):
    path = tmp_path / "neospectra.csv"
    generate_siware_neospectra_axis(path)

    assert not plugin.detector(path.read_bytes(), ".csv")


def test_the_json_is_recognised_by_content(tmp_path):
    path = tmp_path / "measurement.json"
    path.write_text(build_siware_api_json(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".json")


def test_an_incomplete_measurement_is_an_error(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text('{"measurement": {"wavelengths": [1, 2]}}', encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
