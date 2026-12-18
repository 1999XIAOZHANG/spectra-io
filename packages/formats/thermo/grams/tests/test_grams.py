"""Tests for the Thermo GRAMS / SPC plugin."""

from __future__ import annotations

from fixtures_gen.thermo_grams import build_spc
from spectra_io_thermo_grams import plugin


def test_reads_a_single_spectrum(tmp_path):
    path = tmp_path / "synthetic.spc"
    path.write_bytes(build_spc(n_points=32))

    dataset = plugin.reader(path)

    assert dataset.n_points == 32
    assert dataset.n_series == 1
    assert dataset.x.is_increasing()
    assert dataset.x.unit == "cm-1"
    assert dataset.metadata["acq.resolution"] == "4 cm-1"
    assert dataset.metadata["spc.experiment"] == "FT-IR / NIR / FT-Raman"


def test_descending_axis_is_normalised(tmp_path):
    path = tmp_path / "synthetic.spc"
    path.write_bytes(build_spc(n_points=16, first=4000.0, last=500.0))

    dataset = plugin.reader(path)
    assert dataset.x.values[0] == 500.0
    assert dataset.x.values[-1] == 4000.0
    assert dataset.metadata["x.reversed"] is True


def test_reads_a_multi_file_spectrum(tmp_path):
    path = tmp_path / "multi.spc"
    path.write_bytes(build_spc(n_points=16, n_subfiles=3, z_increment=2.0))

    dataset = plugin.reader(path)

    assert dataset.n_series == 3
    assert dataset.y.shape == (16, 3)
    assert dataset.z is not None
    assert list(dataset.z.values) == [0.0, 2.0, 4.0]


def test_version_byte_is_recognised(tmp_path):
    path = tmp_path / "synthetic.spc"
    path.write_bytes(build_spc(n_points=8))
    assert path.read_bytes()[1] == 0x4B
    assert plugin.matches_magic(path.read_bytes()[:64])
