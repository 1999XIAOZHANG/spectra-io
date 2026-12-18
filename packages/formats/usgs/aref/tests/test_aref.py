"""Tests for the USGS AREF plugin."""

from __future__ import annotations

from fixtures_gen.usgs_aref import build_aref
from spectra_io_usgs_aref import plugin


def test_reads_a_dump(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_aref(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.metadata["usgs.record"] == 1
    assert dataset.metadata["usgs.axis_note"] == "no wavelength axis in file"


def test_the_dump_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_aref(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096])


def test_the_axis_is_a_generated_index(tmp_path):
    path = tmp_path / "synthetic.txt"
    path.write_text(build_aref(n_points=8), encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.x.values.tolist() == [float(index) for index in range(8)]
