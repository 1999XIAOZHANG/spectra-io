"""JEOL JDF detection: the magic wins, the shared suffix is only a hint."""

from __future__ import annotations

import pytest
from fixtures_gen.jeol_jdf import build_jeol_jdf
from spectra_io import FormatError, Registry
from spectra_io_jeol_jdf import plugin


def _registry() -> Registry:
    return Registry([plugin])


def test_a_jdf_file_is_claimed_by_magic_without_the_extension(tmp_path):
    path = tmp_path / "spectrum.dat"
    path.write_bytes(build_jeol_jdf())

    assert _registry().detect(path).name == "jeol-jdf"


def test_the_suffix_is_case_insensitive(tmp_path):
    path = tmp_path / "spectrum.JDF"
    path.write_bytes(build_jeol_jdf())

    assert _registry().detect(path).name == "jeol-jdf"


def test_the_extension_alone_is_weak_evidence(tmp_path):
    path = tmp_path / "spectrum.jdf"
    path.write_bytes(b"not a JEOL file")

    assert _registry().detect(path).name == "jeol-jdf"
    with pytest.raises(FormatError, match="not a JEOL"):
        plugin.reader(path)
