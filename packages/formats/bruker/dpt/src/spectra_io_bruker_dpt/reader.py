"""Read the Bruker OPUS .dpt ASCII export.

The .dpt export is a two column table: the wavenumber in cm-1 and the measured
value. Lines that do not hold two numbers are skipped.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: The axis unit of a .dpt export.
X_UNIT = "cm-1"

#: The name we give to the single signal of a .dpt export.
SIGNAL_NAME = "absorbance"


def read_dpt(path: Path | str) -> Dataset:
    """Read a .dpt file into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_dpt(text, source_path=str(path))


def parse_dpt(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a .dpt export."""
    axis: list[float] = []
    values: list[float] = []
    skipped = 0
    for line in text.splitlines():
        pair = _parse_pair(line)
        if pair is None:
            if line.strip():
                skipped += 1
            continue
        axis.append(pair[0])
        values.append(pair[1])

    if not axis:
        raise FormatError(
            "the .dpt file holds no numeric rows",
            format_name="bruker-dpt",
        )

    x = np.asarray(axis, dtype=np.float64)
    y = np.asarray(values, dtype=np.float64)

    metadata = Metadata()
    metadata["dpt.signal"] = SIGNAL_NAME
    metadata["x.unit"] = X_UNIT
    if skipped:
        metadata["dpt.skipped_lines"] = skipped

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="bruker-dpt",
        producer="Bruker OPUS",
        source_path=source_path,
        notes=("OPUS ASCII export",),
    )

    return Dataset(
        x=Axis(x, unit=X_UNIT, label="wavenumber"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _parse_pair(line: str) -> tuple[float, float] | None:
    """Two numbers from a line, comma or whitespace separated."""
    parts = line.replace(",", " ").split()
    if len(parts) < 2:
        return None
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        return None


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a two column .dpt export."""
    if suffix and suffix.lower() != ".dpt":
        return False
    text = head.decode("utf-8", errors="replace")
    rows = 0
    for line in text.splitlines()[:20]:
        if _parse_pair(line) is not None:
            rows += 1
    return rows >= 3
