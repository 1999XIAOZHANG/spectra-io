"""Real files expose detector gaps that synthetic fixtures cannot.

These cases come from samples now committed under ``tests/corpus/public/``.
Each one reads correctly through its own plugin, but the default
``read_dataset`` path picks a different plugin because several vendor readers
claim the same ``.csv``/``.txt`` suffix with a weak content check.

They are marked ``xfail`` on purpose:

- the sample is real, so the evidence is worth keeping;
- the reader is not wrong, the detector is;
- fixing detectors is out of scope for the corpus work and needs its own PR;
- when a case starts passing, pytest reports ``XPASS`` and the marker should be
  removed. The routing gaps are recorded in the xfail reasons below.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from spectra_io import default_registry, read_dataset

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "tests" / "corpus" / "public" / "samples"

ROUTING_CASES = {
    "atr-ftir-plain-csv": "zenodo-23112932-atr-ftir/T09_01_SMu_01.CSV",
    "xps-three-column-txt": "zenodo-25076159-xps/Pristine_vs_K_Poisoned_ZSM5.txt",
}


@pytest.mark.xfail(
    strict=False,
    reason="real export is claimed by another plugin's weak detector; see sample-roadmap.md",
)
@pytest.mark.parametrize("case", sorted(ROUTING_CASES))
def test_read_dataset_reads_the_real_export(case: str) -> None:
    dataset = read_dataset(PUBLIC / ROUTING_CASES[case])
    assert dataset.signals, "a real two-column export must yield at least one signal"


@pytest.mark.xfail(
    strict=False,
    reason="csv treats the first column as a series instead of the axis; see sample-roadmap.md",
)
def test_csv_uses_the_first_column_as_axis() -> None:
    plugin = default_registry().get("csv")
    dataset = plugin.reader(PUBLIC / "zenodo-23112932-atr-ftir/T09_01_SMu_01.CSV")
    assert dataset.signals[0].n_series == 1
