"""Tests for the Agilent/Varian NMR ``fid`` + ``procpar`` plugin."""

from __future__ import annotations

import struct

import pytest
from fixtures_gen.agilent_varian_nmr import build_procpar, build_varian_dataset
from spectra_io import (
    ROLE_FID,
    AmbiguousFormatError,
    FormatError,
    FormatPlugin,
    Registry,
    UnknownFormatError,
    read_dataset,
)
from spectra_io_agilent_varian_nmr import detect_varian_directory, plugin


def test_plugin_contract():
    assert plugin.name == "agilent-varian-nmr"
    assert plugin.vendor == "Agilent/Varian"
    assert plugin.experimental is True
    assert plugin.supports_directories is True
    assert plugin.supports_files is False
    assert plugin.extensions == (".fid",)


def test_directory_is_detected_by_layout(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid")

    registry = Registry([plugin])
    assert registry.detect(folder).name == "agilent-varian-nmr"
    assert read_dataset(folder, registry=registry).provenance.format_name == ("agilent-varian-nmr")


def test_a_dot_fid_file_is_not_claimed(tmp_path):
    path = tmp_path / "sample.fid"
    path.write_bytes(b"sw 10000\n")

    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(path)


def test_fid_signal_has_time_axis_and_role(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=512, sw=10000.0)

    dataset = plugin.reader(folder)

    assert dataset.roles == (ROLE_FID,)
    assert dataset.primary.role == ROLE_FID
    assert dataset.primary.name == "fid"
    assert dataset.primary.x.unit == "s"
    assert dataset.primary.x.is_increasing()
    assert dataset.primary.values.size == 512
    assert dataset.primary.x.values[1] - dataset.primary.x.values[0] == pytest.approx(1.0 / 10000.0)


@pytest.mark.parametrize("float_data", [True, False], ids=["float32", "int32"])
def test_both_numeric_variants(tmp_path, float_data):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=64, float_data=float_data)

    dataset = plugin.reader(folder)

    assert dataset.n_points == 64
    assert dataset.primary.x.is_increasing()


def test_little_endian_data_variant(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=32, motorola=False)

    dataset = plugin.reader(folder)

    assert dataset.n_points == 32
    assert dataset.metadata["varian.header.byte_order"] == ">"
    assert dataset.metadata["varian.header.status"] & 0x0800 == 0


def test_procpar_values_are_kept_in_metadata(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=32, sfrq=500.13)

    dataset = plugin.reader(folder)

    assert dataset.metadata["procpar.sfrq"] == "500.13"
    assert dataset.metadata["procpar.sw"] == "10000.0"
    assert dataset.metadata["varian.header.np"] == 64


def test_missing_procpar_is_refused(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=32)
    (folder / "procpar").unlink()

    with pytest.raises(FormatError, match="procpar"):
        plugin.reader(folder)


def test_missing_sweep_width_is_refused(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=32)
    text = (folder / "procpar").read_text(encoding="ascii")
    text = text.replace("sw 10000.0 10000.0 0 0 0\n", "")
    (folder / "procpar").write_text(text, encoding="ascii")

    with pytest.raises(FormatError, match="sw"):
        plugin.reader(folder)


def test_truncated_fid_is_refused(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=32)
    raw = (folder / "fid").read_bytes()
    (folder / "fid").write_bytes(raw[:60])

    with pytest.raises(FormatError, match="truncated"):
        plugin.reader(folder)


def test_multi_trace_file_is_refused(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=32)
    raw = bytearray((folder / "fid").read_bytes())
    struct.pack_into(">i", raw, 4, 2)  # ntraces = 2
    (folder / "fid").write_bytes(bytes(raw))

    with pytest.raises(FormatError, match="multi-trace"):
        plugin.reader(folder)


def test_bruker_style_directory_is_not_claimed(tmp_path):
    folder = tmp_path / "bruker.d"
    folder.mkdir()
    (folder / "acqus").write_text("##TITLE= bruker\n", encoding="ascii")
    (folder / "fid").write_bytes(b"\x00" * 8)

    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(folder)


def test_two_directory_plugins_with_equal_evidence_are_ambiguous(tmp_path):
    folder = build_varian_dataset(tmp_path / "sample.fid", n_complex=32)
    clone = FormatPlugin(
        name="varian-clone",
        vendor="Demo",
        extensions=(".fid",),
        reader=plugin.reader,
        priority=plugin.priority,
        supports_directories=True,
        supports_files=False,
        directory_entries=("fid", "procpar"),
        directory_detector=detect_varian_directory,
    )

    with pytest.raises(AmbiguousFormatError):
        Registry([plugin, clone]).detect(folder)


def test_procpar_builder_is_deterministic():
    assert build_procpar() == build_procpar()
