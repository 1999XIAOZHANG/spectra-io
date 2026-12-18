"""Read the USGS AREF single column dumps.

The AREF dump is a title line that mentions AREF, followed by bare reflectance
values. The file carries no wavelengths, so the axis is a generated index.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: The marker that identifies an AREF dump.
MARKER = "AREF"

#: The note we attach when the file has no wavelength axis.
AXIS_NOTE = "no wavelength axis in file"


def read_aref(path: Path | str) -> Dataset:
    """Read an AREF dump into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_aref(text, source_path=str(path))


def parse_aref(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of an AREF dump."""
    title = ""
    values: list[float] = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if not values and MARKER in stripped and not _numbers(stripped):
            title = stripped
            continue
        for number in _numbers(stripped):
            values.append(number)

    if not values:
        raise FormatError("the AREF dump holds no values", format_name="usgs-aref")

    y = np.asarray(values, dtype=np.float64)
    x = np.arange(y.size, dtype=np.float64)

    metadata = Metadata()
    if title:
        metadata["title"] = title
        record = _record_number(title)
        if record is not None:
            metadata["usgs.record"] = record
    metadata["usgs.axis_note"] = AXIS_NOTE
    metadata["usgs.signal"] = "reflectance"

    provenance = Provenance(
        format_name="usgs-aref",
        producer="USGS",
        source_path=source_path,
        notes=("USGS AREF single column dump",),
    )

    return Dataset(
        x=Axis(x, unit=None, label="index"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _numbers(line: str) -> list[float]:
    """The numbers of a line."""
    values = []
    for token in line.replace(",", " ").split():
        try:
            values.append(float(token))
        except ValueError:
            return values
    return values


def _record_number(title: str) -> int | None:
    """The record number of an AREF title line."""
    for part in title.replace(",", " ").split():
        if part.lower().startswith("record="):
            try:
                return int(part.split("=", 1)[1])
            except ValueError:
                return None
    return None


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an AREF dump."""
    text = head.decode("utf-8", errors="replace")
    for line in text.splitlines()[:10]:
        stripped = line.strip()
        if stripped and MARKER in stripped and not _numbers(stripped):
            return True
    return False
