"""Read Spectral Evolution .sed files.

A .sed file is an ASCII export: a key/value header, a Data: line, a column
header whose first column is the wavelength, and one row per point.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: The axis unit of a .sed file.
X_UNIT = "nm"

#: Label fragments that mark a column as a reflectance signal.
REFLECTANCE_LABELS = ("reflect",)

#: Label fragments that mark a column as raw detector counts.
COUNTS_LABELS = ("dn", "reference", "target")


def read_sed(path: Path | str) -> Dataset:
    """Read a .sed file into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_sed(text, source_path=str(path))


def parse_sed(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a .sed file."""
    lines = text.splitlines()

    data_index = -1
    for index, line in enumerate(lines):
        if line.strip().lower() == "data:":
            data_index = index
            break
    if data_index < 0:
        raise FormatError(
            "the .sed file has no Data: section", format_name="spectral-evolution-sed"
        )

    metadata = Metadata()
    for line in lines[:data_index]:
        if ":" in line:
            key, _, value = line.partition(":")
            key = key.strip().lower().replace(" ", "_")
            if key:
                metadata[key] = value.strip()

    if data_index + 1 >= len(lines):
        raise FormatError(
            "the .sed file has no column header", format_name="spectral-evolution-sed"
        )
    labels = _split(lines[data_index + 1])
    if len(labels) < 2 or not all(labels):
        raise FormatError(
            "the .sed column header must name the wavelength and each signal",
            format_name="spectral-evolution-sed",
        )

    axis_values = []
    columns = [[] for _ in labels[1:]]
    for number, line in enumerate(lines[data_index + 2 :], start=data_index + 3):
        stripped = line.strip()
        if not stripped:
            continue
        parts = _split(stripped)
        if len(parts) != len(labels):
            raise FormatError(
                f"line {number} has {len(parts)} cells but the header has {len(labels)}",
                format_name="spectral-evolution-sed",
            )
        numbers = []
        for part in parts:
            try:
                numbers.append(float(part))
            except ValueError as exc:
                raise FormatError(
                    f"cannot parse a number on line {number}",
                    format_name="spectral-evolution-sed",
                ) from exc
        axis_values.append(numbers[0])
        for column, value in zip(columns, numbers[1:], strict=False):
            column.append(value)

    if not axis_values:
        raise FormatError("the .sed file has no data rows", format_name="spectral-evolution-sed")

    x = np.asarray(axis_values, dtype=np.float64)
    if len(columns) == 1:
        y = np.asarray(columns[0], dtype=np.float64)
    else:
        y = np.column_stack([np.asarray(column, dtype=np.float64) for column in columns])

    metadata["sed.columns"] = labels[1:]
    metadata["sed.signal_kinds"] = [signal_kind(label) for label in labels[1:]]
    metadata["x.unit"] = X_UNIT

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="spectral-evolution-sed",
        producer="Spectral Evolution",
        source_path=source_path,
        notes=("Spectral Evolution ASCII export",),
    )

    return Dataset(
        x=Axis(x, unit=X_UNIT, label=labels[0]),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def signal_kind(label: str) -> str:
    """Guess what a column measures from its name."""
    lowered = label.strip().lower()
    for fragment in REFLECTANCE_LABELS:
        if fragment in lowered:
            return "reflectance"
    for fragment in COUNTS_LABELS:
        if fragment in lowered:
            return "raw_counts"
    return "unknown"


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a Spectral Evolution export."""
    text = head.decode("utf-8", errors="replace")
    return "Version:" in text and "Instrument:" in text


def _split(line: str) -> list[str]:
    """Split a .sed line on tabs, then commas, then whitespace."""
    if "\t" in line:
        return [part.strip() for part in line.split("\t")]
    if "," in line:
        return [part.strip() for part in line.split(",")]
    return line.split()
