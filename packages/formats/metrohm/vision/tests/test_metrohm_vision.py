"""Tests for the Metrohm Vision Air CSV plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.metrohm_vision import build_metrohm_vision
from spectra_io import FormatError
from spectra_io_metrohm_vision import plugin


def test_reads_a_vision_air_matrix(tmp_path):
    path = tmp_path / "vision.csv"
    path.write_text(build_metrohm_vision(n_points=16, n_samples=4), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 4
    assert dataset.metadata["metrohm.variant"] == "vision-air-csv"
    assert dataset.metadata["title"] == "calibration set"
    assert dataset.metadata["target.fat"][0] == 3.0


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "vision.csv"
    path.write_text(build_metrohm_vision(n_points=12), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".csv")


def test_a_target_only_report_is_an_error(tmp_path):
    path = tmp_path / "vision.csv"
    path.write_text("Metrohm Vision Air export\nSample,protein\nx,12.0\n", encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
