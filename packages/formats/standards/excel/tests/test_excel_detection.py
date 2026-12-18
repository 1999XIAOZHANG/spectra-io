"""Excel detection tests that do not need openpyxl."""

from __future__ import annotations

import builtins

import pytest
from fixtures_gen.excel import build_xlsx
from spectra_io import MissingDependencyError
from spectra_io_excel import plugin, read_excel


def test_detector_requires_a_workbook_not_just_zip():
    head = build_xlsx()[:4096]
    assert plugin.detector is not None
    assert plugin.detector(head, ".xlsx")
    assert not plugin.detector(b"PK\x03\x04not-a-workbook", ".xlsx")
    assert not plugin.detector(head, ".zip")


def test_missing_openpyxl_has_an_install_hint(tmp_path, monkeypatch):
    path = tmp_path / "spectra.xlsx"
    path.write_bytes(build_xlsx())
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "openpyxl":
            raise ImportError("simulated missing openpyxl")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(MissingDependencyError, match=r"spectra-io-excel\[xlsx\]"):
        read_excel(path)
