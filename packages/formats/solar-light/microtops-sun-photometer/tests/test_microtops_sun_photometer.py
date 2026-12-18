"""Tests for the Microtops / AERONET MAN plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.microtops_sun_photometer import build_aeronet_man, build_microtops
from spectra_io import FormatError
from spectra_io_microtops_sun_photometer import plugin


def test_reads_a_microtops_export(tmp_path):
    path = tmp_path / "microtops.txt"
    path.write_text(build_microtops(n_records=5), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 6
    assert dataset.n_series == 5
    assert dataset.x.values.tolist() == [380.0, 440.0, 500.0, 675.0, 870.0, 1020.0]
    assert dataset.metadata["microtops.variant"] == "microtops-text"
    assert np.isnan(dataset.y[-1, 3])


def test_reads_aeronet_man_with_uncertainty(tmp_path):
    path = tmp_path / "man.lev15"
    path.write_text(build_aeronet_man(n_records=4), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 5
    assert dataset.n_series == 4
    assert dataset.metadata["microtops.variant"] == "aeronet-man-ascii"
    assert dataset.metadata["microtops.std_filters_nm"] == [380, 440, 500, 675, 870]


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "microtops.txt"
    path.write_text(build_microtops(n_records=2), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".txt")


def test_a_header_without_aot_columns_is_an_error(tmp_path):
    path = tmp_path / "microtops.txt"
    path.write_text("Microtops II\nSite,value\nx,1.0\n", encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
