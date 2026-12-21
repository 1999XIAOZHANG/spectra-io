"""Tests for the Si-Ware NeoSpectra plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.siware_api import build_siware_api_csv
from fixtures_gen.siware_neospectra import build_neospectra_axis, build_neospectra_wide
from fixtures_gen.siware_neospectra_axis import generate_siware_neospectra_axis
from spectra_io import FormatError, read_dataset
from spectra_io_siware_neospectra import plugin


def test_reads_an_ossl_wide_matrix(tmp_path):
    path = tmp_path / "neospectra.csv"
    path.write_text(build_neospectra_wide(n_points=16, n_samples=3), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 3
    assert dataset.metadata["siware.variant"] == "ossl-wide-csv"
    assert dataset.metadata["sample_id"] == ["uuid-0001", "uuid-0002", "uuid-0003"]
    assert dataset.metadata["target.oc_usda.calc_wt"][0] == 5.0


def test_reads_an_axis_first_export(tmp_path):
    path = tmp_path / "neospectra.csv"
    path.write_text(build_neospectra_axis(n_points=12), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 12
    assert dataset.n_series == 1
    assert dataset.metadata["siware.variant"] == "axis-first-csv"
    assert dataset.x.unit == "nm"


def test_read_dataset_routes_the_axis_first_export_to_this_plugin(tmp_path):
    path = tmp_path / "neospectra.csv"
    generate_siware_neospectra_axis(path)

    dataset = read_dataset(path)

    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "siware-neospectra"


def test_an_api_companion_csv_is_left_to_the_api_plugin(tmp_path):
    path = tmp_path / "stream.csv"
    path.write_text(build_siware_api_csv(n_points=12), encoding="utf-8")

    assert not plugin.detector(path.read_bytes(), ".csv")


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "neospectra.csv"
    path.write_text(build_neospectra_wide(n_points=12), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".csv")


def test_a_schema_only_descriptor_is_an_error(tmp_path):
    path = tmp_path / "neospectra.csv"
    path.write_text(
        "NeoSpectra OSSL column names\nid.layer_uuid_txt,oc_usda.calc_wt\n",
        encoding="utf-8",
    )
    with pytest.raises(FormatError):
        plugin.reader(path)
