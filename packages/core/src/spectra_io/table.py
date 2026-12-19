"""Axis-first spectral text tables.

Many instruments and conversion tools export a spectrum as a text table where
every row is one spectral point and the first column is the spectral axis. This
module holds that parsing so that several plugins can share it.
"""

from __future__ import annotations

import re

import numpy as np

from .errors import FormatError
from .model import Metadata

#: Header names that mark the first column as the spectral axis.
AXIS_LABELS = (
    "x",
    "x-axis",
    "axis",
    "wavelength",
    "wavelengths",
    "wavelength_nm",
    "wavelength_um",
    "wavelength_cm-1",
    "wavenumber",
    "wavenumbers",
    "wavenumber_cm-1",
    "raman shift",
    "nm",
    "um",
)

#: Metadata keys that name the axis unit.
UNIT_KEYS = (
    "x units",
    "xunits",
    "x unit",
    "wavelength units",
    "wavelength_units",
    "units",
)

#: Metadata keys that declare the first column as the axis.
AXIS_KEYS = ("first column", "x axis", "axis", "x-axis", "x values")

#: Unit -> (unit, kind).
UNIT_KINDS = {
    "nm": ("nm", "wavelength"),
    "nanometer": ("nm", "wavelength"),
    "um": ("um", "wavelength"),
    "micron": ("um", "wavelength"),
    "cm-1": ("cm-1", "wavenumber"),
    "cm^-1": ("cm-1", "wavenumber"),
    "1/cm": ("cm-1", "wavenumber"),
    "raman shift": ("cm-1", "raman shift"),
}

#: A line that only holds numbers.
NUMBER_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


class TableData:
    """The result of parsing an axis-first table."""

    def __init__(
        self,
        axis: np.ndarray,
        columns: list[np.ndarray],
        header: list[str],
        axis_label: str,
        axis_unit: str | None,
        axis_kind: str,
        metadata: Metadata,
        notes: list[str],
    ) -> None:
        self.axis = axis
        self.columns = columns
        self.header = header
        self.axis_label = axis_label
        self.axis_unit = axis_unit
        self.axis_kind = axis_kind
        self.metadata = metadata
        self.notes = notes

    @property
    def values(self) -> np.ndarray:
        """The table as a (points, series) array."""
        if not self.columns:
            return np.zeros((self.axis.size, 0), dtype=np.float64)
        if len(self.columns) == 1:
            return self.columns[0][:, None]
        return np.column_stack(self.columns)


def parse_axis_first_table(text: str, *, format_name: str = "table") -> TableData:
    """Parse an axis-first spectral table.

    The table may be preceded by a comment or key/value preamble. The header row
    names the axis in its first cell, and every following row is one spectral
    point.
    """
    lines = text.splitlines()
    metadata = Metadata()
    notes: list[str] = []

    header_index = -1
    header: list[str] = []
    data_start = 0
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith((";", "#")):
            _collect_comment(stripped, metadata, notes)
            continue
        if ":" in stripped and not _looks_numeric(stripped):
            _collect_pair(stripped, metadata)
            continue
        candidate = _split(stripped)
        if len(candidate) < 2:
            continue
        if not _next_is_numeric(lines, index + 1):
            continue
        if _looks_numeric(stripped):
            header_index = index
            header = ["axis"] + [f"series_{column}" for column in range(1, len(candidate))]
            data_start = index
        else:
            header_index = index
            header = candidate
            data_start = index + 1
        break

    if header_index < 0:
        raise FormatError("no spectral table header found", format_name=format_name)

    axis_values: list[float] = []
    columns: list[list[float]] = [[] for _ in header[1:]]
    for line in lines[data_start:]:
        stripped = line.strip()
        if not stripped or stripped.startswith((";", "#")):
            continue
        parts = _split(stripped)
        if len(parts) != len(header):
            notes.append(f"skipped a row with {len(parts)} cells")
            continue
        numbers = []
        broken = False
        for part in parts:
            try:
                numbers.append(float(part))
            except ValueError:
                broken = True
                break
        if broken:
            notes.append("skipped a row with a non numeric cell")
            continue
        axis_values.append(numbers[0])
        for column, value in zip(columns, numbers[1:], strict=False):
            column.append(value)

    if not axis_values:
        raise FormatError("the spectral table has no numeric rows", format_name=format_name)

    axis = np.asarray(axis_values, dtype=np.float64)
    unit, kind = axis_unit(header[0], metadata)
    metadata["table.axis_label"] = header[0]
    metadata["table.columns"] = header[1:]
    if notes:
        metadata["table.notes"] = notes[:10]

    return TableData(
        axis=axis,
        columns=[np.asarray(column, dtype=np.float64) for column in columns],
        header=header,
        axis_label=header[0],
        axis_unit=unit,
        axis_kind=kind,
        metadata=metadata,
        notes=notes,
    )


def axis_unit(label: str, metadata: Metadata) -> tuple[str | None, str]:
    """The unit and kind of the axis, from the header or the metadata."""
    lowered = label.strip().lower()
    for suffix, unit in (("_nm", "nm"), ("_um", "um"), ("_cm-1", "cm-1")):
        if lowered.endswith(suffix):
            return UNIT_KINDS.get(unit, (unit, "wavelength"))
    for key in UNIT_KEYS:
        value = metadata.get(key) or metadata.get(key.replace(" ", "_"))
        if isinstance(value, str) and value.strip():
            return UNIT_KINDS.get(value.strip().lower(), (value.strip(), "unknown"))
    if lowered in AXIS_LABELS:
        return None, "index"
    return None, "unknown"


def looks_like_axis_first(text: str, *, allow_headerless: bool = False) -> bool:
    """True when the text looks like an axis-first table."""
    lowered = text.lower()
    for key in AXIS_KEYS:
        if key in lowered:
            return True
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith((";", "#")):
            continue
        first = _split(stripped)[0].strip().lower()
        if first in AXIS_LABELS:
            return True
        break
    rows = [
        _split(line.strip())
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith((";", "#"))
    ]
    if allow_headerless and len(rows) >= 2:
        width = len(rows[0])
        if (
            width >= 2
            and len(rows[1]) == width
            and all(_looks_numeric(" ".join(row)) for row in rows[:2])
        ):
            return True
    return False


def _collect_comment(line: str, metadata: Metadata, notes: list[str]) -> None:
    """Keep a comment line as a note, or as metadata when it is a pair."""
    body = line.lstrip(";#").strip()
    if ":" in body:
        _collect_pair(body, metadata)
        return
    notes.append(body)


def _collect_pair(line: str, metadata: Metadata) -> None:
    """Store a key: value line as metadata."""
    key, _, value = line.partition(":")
    key = key.strip().lower().replace(" ", "_")
    value = value.strip()
    if key:
        metadata[key] = value


def _looks_numeric(text: str) -> bool:
    """True when every whitespace separated token is a number."""
    tokens = text.replace(",", " ").replace("\t", " ").split()
    if not tokens:
        return False
    return all(NUMBER_RE.match(token) for token in tokens)


def _next_is_numeric(lines: list[str], start: int) -> bool:
    """True when the next non empty line holds numbers."""
    for line in lines[start:]:
        stripped = line.strip()
        if not stripped or stripped.startswith((";", "#")):
            continue
        return _looks_numeric(stripped)
    return False


def _split(line: str) -> list[str]:
    """Split a line on the delimiter, or on whitespace."""
    if "," in line:
        return [part.strip() for part in line.split(",")]
    if "\t" in line:
        return [part.strip() for part in line.split("\t")]
    return line.split()
