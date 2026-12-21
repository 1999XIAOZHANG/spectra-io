"""Tests for the Ocean Optics / Ocean Insight text plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.ocean_optics_text import (
    build_ocean_jaz,
    build_ocean_text,
    build_ocean_transmission,
)
from spectra_io import FormatError
from spectra_io_ocean_optics_text import plugin


def test_reads_a_spectrasuite_export(tmp_path):
    path = tmp_path / "oo.txt"
    path.write_text(build_ocean_text(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.x.unit == "nm"
    assert dataset.metadata["ocean.variant"] == "two-column"
    assert dataset.metadata["ocean.signal_kind"] == "processed"
    assert dataset.primary.name == "processed"


def test_reads_a_multi_column_export(tmp_path):
    text = (
        "SpectraSuite Data File\n"
        ">>>>>Begin Absorbance Data<<<<<\n"
        "400.0,0.1,0.2\n"
        "410.0,0.15,0.25\n"
    )
    path = tmp_path / "oo.csv"
    path.write_text(text, encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 2
    assert dataset.n_series == 2
    assert dataset.primary.name == "absorbance"
    assert dataset.metadata["ocean.variant"] == "multi-column"


def test_reads_jaz_multichannel_columns(tmp_path):
    path = tmp_path / "jaz.jaz"
    path.write_text(build_ocean_jaz(n_points=12), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 12
    assert len(dataset.signals) == 4
    assert dataset.signals[0].name == "processed"
    assert dataset.signals[2].name == "white_reference"


def test_reads_a_headerless_transmission_trace(tmp_path):
    path = tmp_path / "sample.Master.Transmission"
    path.write_text(build_ocean_transmission(n_points=8), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 8
    assert dataset.metadata["ocean.variant"] == "headerless-two-column"
    assert dataset.metadata["ocean.signal_kind"] == "transmittance"
    assert dataset.primary.name == "transmittance"


def test_a_descending_wavelength_column_is_an_error(tmp_path):
    text = (
        "SpectraSuite Data File\n"
        ">>>>>Begin Processed Spectral Data<<<<<\n"
        "410.0,0.1\n"
        "400.0,0.2\n"
    )
    path = tmp_path / "descending.txt"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_absolute_irradiance_banner_sets_irradiance(tmp_path):
    text = build_ocean_jaz(n_points=8).replace("Jaz Data File", "Jaz Absolute Irradiance File")
    path = tmp_path / "irrad.JazIrrad"
    path.write_text(text, encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.signals[0].name == "irradiance"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "oo.txt"
    path.write_text(build_ocean_text(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".txt")


def test_a_broken_data_block_is_an_error(tmp_path):
    text = "SpectraSuite Data File\n>>>>>Begin Processed Spectral Data<<<<<\n400.0\tbroken\n"
    path = tmp_path / "broken.txt"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
