"""Tests for the Thermo GRAMS / SPC plugin."""

from __future__ import annotations

import zipfile

import pytest
from fixtures_gen.thermo_grams import build_spc
from spectra_io import FormatError, write_dataset
from spectra_io_thermo_grams import plugin
from spectra_io_thermo_grams.reader import read_spc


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
    assert plugin.detector(path.read_bytes()[:4096], ".spc")


def test_a_zip_archive_is_never_claimed_as_an_spc_file(tmp_path):
    """The ZIP local header carries ``K`` = 0x4B at the SPC version byte."""
    archive = tmp_path / "archive.spc"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("readme.txt", "not a spectrum\n" * 200)
    head = archive.read_bytes()[:4096]
    assert head[:4] == b"PK\x03\x04"

    assert not plugin.detector(head, ".spc")

    with pytest.raises(FormatError) as info:
        read_spc(archive)
    assert info.value.format_name == "thermo-grams"
    assert "ZIP" in str(info.value)


@pytest.mark.parametrize(
    "head",
    [
        b"\x04MNIR\x073.1.0.0\x01\x00\x00\x00}\x00\x00\x00\x80\x00\x00\x00" + b"\x00" * 240,
        b"\x00K" + b"\x00" * 510,
        b"\x00L" + b"\x00" * 510,
        b"\x00M" + b"\x00" * 510,
    ],
    ids=["mnir-text-like", "short-k", "zero-l", "zero-m"],
)
def test_a_bare_version_byte_is_not_enough(head):
    """A single byte at offset 1 is too weak without the rest of the header."""
    assert not plugin.detector(head, ".spc")


def test_written_float32_file_reads_back(tmp_path):
    source = tmp_path / "synthetic.spc"
    source.write_bytes(build_spc(n_points=32))
    dataset = plugin.reader(source)

    target = tmp_path / "written.spc"
    write_dataset(target, dataset)
    roundtrip = plugin.reader(target)

    assert target.read_bytes()[1] == 0x4B
    assert roundtrip.n_points == dataset.n_points
    assert roundtrip.x.unit == dataset.x.unit
    assert (roundtrip.y == dataset.y.astype("float32")).all()


def test_a_truncated_spc_is_not_detected_from_content(tmp_path):
    path = tmp_path / "short.bin"
    path.write_bytes(build_spc(n_points=8)[:256])

    assert not plugin.detector(path.read_bytes(), ".bin")
