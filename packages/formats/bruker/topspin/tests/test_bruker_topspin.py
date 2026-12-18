"""Tests for the Bruker TopSpin ``.d`` directory plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.bruker_topspin import build_topspin_dataset
from spectra_io import (
    ROLE_FID,
    ROLE_SAMPLE,
    ROLE_TIME_DOMAIN,
    FormatError,
    Registry,
    UnknownFormatError,
    read_dataset,
)
from spectra_io_bruker_topspin import plugin


def test_roles_are_exported_by_core():
    assert ROLE_FID == "fid"
    assert ROLE_TIME_DOMAIN == "time_domain"


def test_directory_is_detected_by_layout(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d")

    registry = Registry([plugin])
    assert registry.detect(folder).name == "bruker-topspin"
    assert read_dataset(folder, registry=registry).provenance.format_name == "bruker-topspin"


def test_a_dot_d_file_is_not_claimed(tmp_path):
    path = tmp_path / "sample.d"
    path.write_bytes(b"##TITLE= not a directory")

    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(path)


def test_processed_spectrum_is_primary_and_fid_is_extra(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d")

    dataset = plugin.reader(folder)

    assert dataset.roles == (ROLE_SAMPLE, ROLE_FID)
    assert dataset.primary.role == ROLE_SAMPLE
    assert dataset.primary.name == "spectrum"
    assert dataset.primary.x.unit == "ppm"
    assert dataset.primary.x.is_increasing()
    assert dataset.n_points == 2048


def test_fid_signal_has_time_axis_and_role(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d", n_complex=512, sw_h=10000.0)

    dataset = plugin.reader(folder)
    fid = dataset.get_signal(role="fid")

    assert fid.role == ROLE_FID
    assert fid.name == "fid"
    assert fid.x.unit == "s"
    assert fid.x.is_increasing()
    assert fid.values.size == 512
    assert fid.x.values[1] - fid.x.values[0] == pytest.approx(1.0 / 10000.0)


def test_no_unknown_role_is_used_for_time_domain(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d")

    dataset = plugin.reader(folder)

    assert "unknown" not in dataset.roles
    assert dataset.fid is not None
    assert dataset.time_domain is dataset.fid


def test_select_and_to_table_use_the_fid_role(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d", si=64)

    dataset = plugin.reader(folder)
    selected = dataset.select(role="fid")

    assert selected.roles == (ROLE_FID,)
    assert selected.x.unit == "s"

    primary_table = dataset.to_table()
    assert set(primary_table["role"]) == {ROLE_SAMPLE}
    fid_table = dataset.to_table(signal="fid")
    assert set(fid_table["role"]) == {ROLE_FID}


def test_processed_spectrum_is_not_overwritten_by_the_fid(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d", si=128)

    dataset = plugin.reader(folder)

    assert dataset.sample is dataset.primary
    assert dataset.sample.name == "spectrum"
    assert dataset.sample.x.unit == "ppm"
    assert dataset.sample is not dataset.fid


def test_without_processed_data_the_fid_is_primary(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d", with_processed=False)

    dataset = plugin.reader(folder)

    assert len(dataset.signals) == 1
    assert dataset.primary.role == ROLE_FID
    assert dataset.primary.x.unit == "s"


def test_missing_sw_h_is_refused(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d")
    acqus = (folder / "acqus").read_text(encoding="ascii").replace("##$SW_h= 10000.0\n", "")
    (folder / "acqus").write_text(acqus, encoding="ascii")

    with pytest.raises(FormatError, match="SW_h"):
        plugin.reader(folder)


def test_truncated_fid_is_refused(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d", with_processed=False)
    (folder / "fid").write_bytes(b"\x00\x00")

    with pytest.raises(FormatError, match="complex FID"):
        plugin.reader(folder)


def test_ser_only_dataset_is_refused(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d", with_processed=False)
    (folder / "fid").rename(folder / "ser")

    with pytest.raises(FormatError, match="ser"):
        plugin.reader(folder)


def test_varian_style_directory_is_not_claimed(tmp_path):
    """A Varian ``fid`` + ``procpar`` directory has no acqus and is not ours."""
    folder = tmp_path / "varian.fid"
    folder.mkdir()
    (folder / "fid").write_bytes(np.zeros(8, dtype=">i4").tobytes())
    (folder / "procpar").write_text("sw 10000 10000 0 0 0\nnp 1024 1024 0 0 0\n", encoding="ascii")

    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(folder)
