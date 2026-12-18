"""Tests for the Felix F-750 DataViewer plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.felix_f750 import build_felix_f750
from spectra_io import FormatError
from spectra_io_felix_f750 import plugin


def test_reads_a_dataviewer_matrix(tmp_path):
    path = tmp_path / "f750.csv"
    path.write_text(build_felix_f750(n_points=16, n_samples=4), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 4
    assert dataset.x.values[0] == 285.0
    assert dataset.metadata["felix.variant"] == "dataviewer-wide-csv"
    assert dataset.metadata["target.DM"][0] == 14.0
    assert dataset.metadata["felix.row_metadata"][0]["Cultivar"] == "Keitt"


def test_the_public_header_is_recognised_without_a_banner():
    text = build_felix_f750(n_points=12).split("\n", 1)[1]
    assert plugin.detector(text.encode("utf-8"), ".csv")


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "f750.csv"
    path.write_text(build_felix_f750(n_points=12), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".csv")


def test_a_non_numeric_spectral_cell_is_an_error(tmp_path):
    text = (
        "F-750 DataViewer export\n"
        "Set,DM,285,288,291,294,297,300,303,306,309,312,315,318\n"
        "1,14.0,0.1,0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9,1.0,1.1,broken\n"
    )
    path = tmp_path / "broken.csv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
