"""Agilent ChemStation detection against the formats it must not steal.

The file detector is content-first, so the 179/130/131 headers must win over a
misleading extension; the directory detector must coexist with Bruker TopSpin
and report a mixed layout as ambiguous instead of guessing.
"""

from __future__ import annotations

import pytest
from fixtures_gen.agilent_chemstation import (
    build_ch_fid_179,
    build_ch_uv_130,
    build_chemstation_directory,
    build_uv_131,
)
from fixtures_gen.bruker_topspin import build_acqus, build_fid, build_topspin_dataset
from spectra_io import (
    AmbiguousFormatError,
    FormatError,
    Registry,
    UnknownFormatError,
    read_dataset,
)
from spectra_io_agilent_chemstation import plugin as agilent_plugin
from spectra_io_bruker_topspin import plugin as bruker_plugin


def _registry() -> Registry:
    return Registry([agilent_plugin, bruker_plugin])


def test_detects_a_179_ch_file(tmp_path):
    path = tmp_path / "FID1A.ch"
    path.write_bytes(build_ch_fid_179())

    assert _registry().detect(path).name == "agilent-chemstation"


def test_detects_a_130_ch_file(tmp_path):
    path = tmp_path / "DAD1A.ch"
    path.write_bytes(build_ch_uv_130())

    assert _registry().detect(path).name == "agilent-chemstation"


def test_detects_a_131_uv_file(tmp_path):
    path = tmp_path / "DAD1.uv"
    path.write_bytes(build_uv_131())

    assert _registry().detect(path).name == "agilent-chemstation"


def test_detects_a_chemstation_file_without_the_extension(tmp_path):
    path = tmp_path / "renamed.bin"
    path.write_bytes(build_ch_fid_179())

    assert _registry().detect(path).name == "agilent-chemstation"


def test_random_ch_bytes_fail_before_returning_any_data(tmp_path):
    path = tmp_path / "broken.ch"
    path.write_bytes(b"random bytes that only have the extension")

    with pytest.raises(FormatError):
        read_dataset(path, registry=_registry())


def test_a_bruker_directory_stays_with_bruker(tmp_path):
    folder = build_topspin_dataset(tmp_path / "sample.d")

    assert _registry().detect(folder).name == "bruker-topspin"


def test_a_synthetic_d_directory_is_claimed(tmp_path):
    folder = build_chemstation_directory(tmp_path / "sample.D")

    assert _registry().detect(folder).name == "agilent-chemstation"
    dataset = read_dataset(folder, registry=_registry())
    assert len(dataset.signals) == 3
    assert dataset.primary.name == "DAD1A"


def test_a_directory_with_both_layouts_is_ambiguous(tmp_path):
    folder = tmp_path / "mixed.d"
    folder.mkdir()
    (folder / "acqus").write_bytes(build_acqus())
    (folder / "fid").write_bytes(build_fid())
    (folder / "FID1A.ch").write_bytes(build_ch_fid_179())

    with pytest.raises(AmbiguousFormatError):
        _registry().detect(folder)


@pytest.mark.parametrize("entry_name", [None, "scan.ms"], ids=["empty", "ms-only"])
def test_directories_without_channels_are_unknown(tmp_path, entry_name):
    folder = tmp_path / "unknown.D"
    folder.mkdir()
    if entry_name is not None:
        (folder / entry_name).write_bytes(b"synthetic MS placeholder")

    with pytest.raises(UnknownFormatError):
        Registry([agilent_plugin]).detect(folder)
