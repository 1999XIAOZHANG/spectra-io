"""Real files expose detector gaps that synthetic fixtures cannot.

These cases come from samples now committed under ``tests/corpus/public/``.
The ATR-FTIR export is a headerless two-column table: after the v1.5 P0
arbitration fix it must be claimed by ``spectral-table``, so the first column is
the axis and the second column is the single series. The remaining XPS export
still needs its own detector work and is pinned with a strict xfail.

The Bruker JCAMP-DX NTUPLES export is claimed by ``jcamp-dx`` because the plugin
now detects its ``##TITLE=`` head by content, which outranks the generic table
reader that used to win on its 67000 numeric lines.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from spectra_io import read_dataset

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "tests" / "corpus" / "public" / "samples"

ROUTING_CASES = [
    pytest.param(
        "zenodo-23112932-atr-ftir/T09_01_SMu_01.CSV",
        "spectral-table",
        1,
        id="atr-ftir-plain-csv",
    ),
    pytest.param(
        "zenodo-25076159-xps/Pristine_vs_K_Poisoned_ZSM5.txt",
        "spectral-table",
        1,
        id="xps-three-column-txt",
        marks=pytest.mark.xfail(
            strict=True,
            reason="the XPS text export still needs a vendor or axis-first detector",
        ),
    ),
    pytest.param(
        "zenodo-4043154-blood-ntuples/Sample-blood-20.dx",
        "jcamp-dx",
        2,
        id="bruker-jcamp-ntuples",
    ),
]


@pytest.mark.parametrize(("relative", "format_name", "n_series"), ROUTING_CASES)
def test_read_dataset_reads_the_real_export(
    relative: str,
    format_name: str,
    n_series: int,
) -> None:
    dataset = read_dataset(PUBLIC / relative)

    assert dataset.signals, "a real export must yield at least one signal"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == format_name
    assert dataset.signals[0].n_series == n_series
