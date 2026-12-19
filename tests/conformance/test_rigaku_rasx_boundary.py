"""Rigaku ``.rasx`` and ASCII ``.ras`` must never claim each other.

The two formats share a stem and a vendor but not a container: ``.ras`` is an
ASCII keyword file, ``.rasx`` is a ZIP archive. These tests pin the boundary
from both directions so a future ``startswith(".ras")`` or ``path.stem`` check
in the ASCII detector cannot silently steal a ``.rasx`` archive.
"""

from __future__ import annotations

import pytest
from fixtures_gen.rigaku_rasx import build_rasx
from fixtures_gen.xrd_ascii import build_ras
from spectra_io import FormatError, Registry, UnknownFormatError
from spectra_io_rigaku_rasx import detect as detect_rasx
from spectra_io_rigaku_rasx import plugin as rasx_plugin
from spectra_io_xrd_ascii import detect as detect_ascii
from spectra_io_xrd_ascii import plugin as ascii_plugin


def _registry() -> Registry:
    return Registry([ascii_plugin, rasx_plugin])


def test_a_rasx_archive_is_claimed_by_the_rasx_plugin(tmp_path):
    path = tmp_path / "pattern.rasx"
    path.write_bytes(build_rasx())

    assert detect_rasx(path.read_bytes()[:4096], ".rasx")
    assert _registry().detect(path).name == "rigaku-rasx"


def test_a_ras_file_is_still_claimed_by_xrd_ascii(tmp_path):
    path = tmp_path / "pattern.ras"
    path.write_text(build_ras(blocks=2), encoding="utf-8")

    assert detect_ascii(path.read_bytes()[:4096], ".ras")
    assert _registry().detect(path).name == "xrd-ascii"


def test_the_two_detectors_reject_each_others_suffix():
    rasx_head = build_rasx()[:4096]
    ras_head = build_ras().encode("utf-8")[:4096]

    assert not detect_ascii(rasx_head, ".rasx")
    assert not detect_rasx(ras_head, ".ras")
    assert not detect_ascii(rasx_head, ".ras")
    assert not detect_rasx(ras_head, ".rasx")


def test_ascii_ras_content_in_a_rasx_name_is_not_stolen_by_xrd_ascii(tmp_path):
    """A ZIP-less ``.rasx`` must not fall back to the ASCII reader by stem."""
    path = tmp_path / "pattern.rasx"
    path.write_text(build_ras(blocks=1), encoding="utf-8")

    assert not detect_ascii(path.read_bytes()[:4096], ".rasx")
    assert _registry().detect(path).name == "rigaku-rasx"
    with pytest.raises(FormatError, match="ZIP"):
        _registry().get("rigaku-rasx").reader(path)


def test_a_zip_archive_named_ras_is_not_stolen_by_the_rasx_plugin(tmp_path):
    path = tmp_path / "pattern.ras"
    path.write_bytes(build_rasx())

    assert not detect_rasx(path.read_bytes()[:4096], ".ras")
    assert _registry().detect(path).name == "xrd-ascii"
    with pytest.raises(FormatError):
        _registry().get("xrd-ascii").reader(path)


def test_the_rasx_plugin_alone_never_claims_a_ras_file(tmp_path):
    path = tmp_path / "pattern.ras"
    path.write_text(build_ras(blocks=1), encoding="utf-8")

    with pytest.raises(UnknownFormatError):
        Registry([rasx_plugin]).detect(path)
