"""Tests for the FOSS WinISI / ISIscan text plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.foss_winisi_text import build_foss_winisi_csv, build_foss_winisi_text
from spectra_io import FormatError
from spectra_io_foss_winisi_text import plugin


def test_reads_a_wavelengths_block(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_foss_winisi_text(n_points=16, n_samples=4), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 4
    assert dataset.metadata["foss.variant"] == "wavelengths-block"
    assert dataset.metadata["sample_id"][0] == "sample_001"
    assert dataset.x.unit == "nm"


def test_reads_the_wide_csv_with_targets(tmp_path):
    path = tmp_path / "synthetic.csv"
    path.write_text(build_foss_winisi_csv(n_points=16, n_samples=3), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 3
    assert dataset.metadata["foss.variant"] == "numeric-header"
    assert dataset.metadata["target.protein"][0] == 12.0
    assert dataset.metadata["target.moisture"][2] == 9.6


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_foss_winisi_text(n_points=12), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".txt")


def test_a_broken_block_is_an_error(tmp_path):
    text = (
        "ISIscan export\n"
        "Wavelengths:\n"
        "1000,1004,1008,1012,1016,1020,1024,1028,1032,1036,1040,1044\n"
        "p0,p1,p2,p3,p4,p5,p6,p7,p8,p9,p10,p11\n"
        "broken,row\n"
    )
    path = tmp_path / "broken.txt"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
