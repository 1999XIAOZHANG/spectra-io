"""Real files expose detector gaps that synthetic fixtures cannot.

These cases come from samples now committed under ``tests/corpus/public/``.
The ATR-FTIR export is a headerless two-column table: after the v1.5 P0
arbitration fix it must be claimed by ``spectral-table``, so the first column is
the axis and the second column is the single series. The remaining XPS export
still needs its own detector work and is pinned with a strict xfail.

The Bruker JCAMP-DX NTUPLES export is readable (L2, see test_corpus_l2.py), but
``spectral-matrix`` claims its 67000 numeric lines before ``jcamp-dx`` does; that
is a detector gap, not a reader failure, so it is pinned here as well.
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
        id="atr-ftir-plain-csv",
    ),
    pytest.param(
        "zenodo-25076159-xps/Pristine_vs_K_Poisoned_ZSM5.txt",
        id="xps-three-column-txt",
        marks=pytest.mark.xfail(
            strict=True,
            reason="the XPS text export still needs a vendor or axis-first detector",
        ),
    ),
    pytest.param(
        "zenodo-4043154-blood-ntuples/Sample-blood-20.dx",
        id="bruker-jcamp-ntuples",
        marks=pytest.mark.xfail(
            strict=True,
            reason="spectral-matrix wins the arbitration on the long NTUPLES table",
        ),
    ),
]


@pytest.mark.parametrize("relative", ROUTING_CASES)
def test_read_dataset_reads_the_real_export(relative: str) -> None:
    dataset = read_dataset(PUBLIC / relative)

    assert dataset.signals, "a real export must yield at least one signal"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "spectral-table"
    assert dataset.signals[0].n_series == 1
