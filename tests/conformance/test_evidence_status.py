"""The ``experimental`` flag must agree with the evidence level.

``docs/formats/evidence.json`` is the single source of truth for how well a
format is verified, and the support matrix renders that level next to the
plugin's own maturity claim. A mismatch is either an over-claim (a
synthetic-only plugin that reads as stable) or needless hedging (a format with
real, committed samples that still presents as experimental).

The rule is one-directional: only ``real-l2`` may be stable, so every other
level must declare ``experimental=True``. ``real-l2`` stays ``False``, because
a format asserted against real files should not describe itself as
experimental.
"""

from __future__ import annotations

import json
from pathlib import Path

from spectra_io import list_formats

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs" / "formats" / "evidence.json"
MATRIX = ROOT / "docs" / "formats" / "README.md"

#: The only level allowed to leave ``experimental`` at its default of False.
REAL_LEVEL = "real-l2"

#: Text the generator renders for a cell that claims no evidence at all, or
#: for synthetic samples whose plugin never declared the flag.
UNDECLARED = "not declared"


def _levels() -> dict[str, str]:
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))["formats"]


def _matrix_evidence_cells() -> dict[str, str]:
    """Format key -> Evidence cell, read from the generated support matrix."""
    cells: dict[str, str] = {}
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| "):
            continue
        row = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(row) != 7 or row[0] == "Format" or set(row[0]) == {"-"}:
            continue
        cells[row[0]] = row[5]
    return cells


def test_only_real_l2_formats_are_not_experimental() -> None:
    levels = _levels()
    wrong: list[str] = []
    for plugin in list_formats():
        level = levels[plugin.name]
        expected = level != REAL_LEVEL
        if plugin.experimental is not expected:
            wrong.append(f"{plugin.name} (evidence={level}, experimental={plugin.experimental})")
    assert not wrong, "experimental disagrees with the evidence level: " + ", ".join(sorted(wrong))


def test_support_matrix_has_no_not_declared_cell() -> None:
    cells = _matrix_evidence_cells()
    assert set(cells) == {plugin.name for plugin in list_formats()}, (
        "docs/formats/README.md is out of date; run tools/support-matrix/generate.py"
    )
    undeclared = sorted(name for name, cell in cells.items() if UNDECLARED in cell)
    assert not undeclared, (
        "the support matrix still has undeclared evidence cells for "
        + ", ".join(undeclared)
        + "; every non-real-l2 plugin must declare experimental=True"
    )
