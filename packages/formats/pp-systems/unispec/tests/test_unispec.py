"""Tests for the PP Systems UniSpec plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.pp_systems_unispec import build_unispec
from spectra_io import FormatError
from spectra_io_pp_systems_unispec import plugin, read_unispec


def test_unispec_sc_export(tmp_path):
    path = tmp_path / "field.SPT"
    path.write_text(build_unispec(variant="sc", points=8), encoding="utf-8")

    dataset = read_unispec(path)

    assert dataset.n_points == 8
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.primary.name == "reflectance"
    assert dataset.primary.role == "sample"
    assert dataset.metadata["pp_systems.variant"] == "sc"
    assert dataset.reference is not None
    assert dataset.reference.name == "dn_white"
    assert dataset.get_signal(name="dn_target").role == "sample"
    assert dataset.metadata["pp_systems.file"] == "synthetic.SPT"


def test_unispec_dc_export_exposes_two_channels(tmp_path):
    path = tmp_path / "field.SPU"
    path.write_text(build_unispec(variant="dc", points=6), encoding="utf-8")

    dataset = read_unispec(path)

    assert dataset.metadata["pp_systems.variant"] == "dc"
    assert dataset.primary.name == "reflectance"
    assert dataset.get_signal(name="channel_a_dn").values.shape == (6,)
    assert dataset.get_signal(name="channel_b_dn").values.shape == (6,)


def test_detector_needs_an_axis_column(tmp_path):
    assert plugin.detector is not None
    assert plugin.detector(build_unispec().encode(), ".spt")
    assert not plugin.detector(b"1,2,3\n4,5,6\n", ".spt")
    assert not plugin.detector(build_unispec().encode(), ".csv")


def test_empty_export_raises():
    from spectra_io_pp_systems_unispec import parse_unispec

    with pytest.raises(FormatError):
        parse_unispec("File: empty\nNotes: nothing\n")
