"""Tests for the Spectral Evolution .sed plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.spectral_evolution_sed import build_sed
from spectra_io_spectral_evolution_sed import plugin


def test_reads_an_export(tmp_path):
    path = tmp_path / "synthetic.sed"
    path.write_text(build_sed(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 2
    assert dataset.x.unit == "nm"
    assert dataset.x.values[0] == 400.0


def test_header_pairs_become_metadata(tmp_path):
    path = tmp_path / "synthetic.sed"
    path.write_text(build_sed(n_points=8), encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.metadata["instrument"] == "PSR-3500"
    assert dataset.metadata["version"] == "4.0"


def test_signal_kinds_are_guessed(tmp_path):
    path = tmp_path / "synthetic.sed"
    path.write_text(build_sed(n_points=8), encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.metadata["sed.signal_kinds"] == ["raw_counts", "reflectance"]


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.sed"
    path.write_text(build_sed(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y[:, 1]))
    assert abs(dataset.x.values[peak] - 1000.0) < 60.0


def test_a_missing_data_section_is_rejected(tmp_path):
    from spectra_io import FormatError

    path = tmp_path / "broken.sed"
    path.write_text("Version: 4.0\nInstrument: X\n", encoding="utf-8")
    try:
        plugin.reader(path)
    except FormatError:
        pass
    else:
        raise AssertionError("expected a FormatError")
