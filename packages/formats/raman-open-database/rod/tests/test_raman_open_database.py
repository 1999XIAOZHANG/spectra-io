"""Tests for the Raman Open Database plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.raman_open_database import build_rod
from spectra_io import FormatError
from spectra_io_raman_open_database import plugin


def _write(tmp_path, **kwargs):
    path = tmp_path / "synthetic.rod"
    path.write_text(build_rod(**kwargs), encoding="utf-8")
    return path


def test_reads_a_spectrum(tmp_path):
    dataset = plugin.reader(_write(tmp_path))

    assert dataset.n_points == 64
    assert dataset.n_series == 1
    assert dataset.x.unit == "cm-1"
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == 100.0


def test_the_peaks_are_where_they_should_be(tmp_path):
    dataset = plugin.reader(_write(tmp_path))
    position = float(dataset.x.values[int(np.argmax(dataset.y))])
    assert abs(position - 620.0) < 30.0


def test_measurement_metadata_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path))

    assert dataset.metadata["rod.code"] == "9000001"
    assert dataset.metadata["sample.mineral"] == "Diamond"
    assert dataset.metadata["sample.formula"] == "C"
    assert dataset.metadata["rod.device.model"] == "T64000"
    assert dataset.metadata["rod.laser_wavelength_nm"] == 532.0
    assert dataset.metadata["rod.range_min"] == 100.0
    assert dataset.metadata["rod.temperature_k"] == 300.0


def test_quoted_and_multiline_values_do_not_break_the_loop(tmp_path):
    dataset = plugin.reader(_write(tmp_path))
    assert dataset.metadata["sample.name"] == "carbon"
    assert dataset.metadata["rod.block"] == "9000001"


def test_a_descending_table_is_reordered(tmp_path):
    dataset = plugin.reader(_write(tmp_path, reverse=True))

    assert dataset.x.is_increasing()
    assert dataset.metadata["x.reordered"] is True


def test_rows_that_are_not_numeric_are_skipped(tmp_path):
    text = build_rod(n_points=8).replace("100.0 ", "unknown ", 1)
    path = tmp_path / "patched.rod"
    path.write_text(text, encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.n_points == 7


def test_the_export_is_recognised_by_content(tmp_path):
    head = _write(tmp_path).read_bytes()[:4096]

    assert plugin.detector(head, ".rod")
    assert plugin.detector(head, ".txt")
    assert not plugin.detector(head, ".csv")


def test_a_cif_file_without_a_spectrum_is_rejected(tmp_path):
    path = tmp_path / "structure.rod"
    path.write_text(
        "#\\#CIF_2.0\ndata_1\n"
        "_chemical_formula_sum  'C'\n"
        "_raman_determination_method experimental\n",
        encoding="utf-8",
    )

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_a_non_cif_file_is_rejected(tmp_path):
    path = tmp_path / "plain.rod"
    path.write_text("shift,intensity\n100,5\n", encoding="utf-8")

    with pytest.raises(FormatError):
        plugin.reader(path)
