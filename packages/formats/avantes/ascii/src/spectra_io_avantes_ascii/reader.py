"""Read the Avantes AvaSoft ASCII exports.

Two layouts: the wave table, a semicolon delimited table whose first column is
the wavelength, and the .IRR file, a two column whitespace separated trace.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: The header cell that marks a wave table.
WAVE_HEADER = "wave"


def read_avantes_ascii(path: Path | str) -> Dataset:
    """Read an AvaSoft ASCII export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_avantes_ascii(text, source_path=str(path))


def parse_avantes_ascii(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of an AvaSoft ASCII export."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise FormatError("the export is empty", format_name="avantes-ascii")

    header_index = -1
    for index, line in enumerate(lines):
        first = _split(line)[0].strip().lower()
        if first == WAVE_HEADER:
            header_index = index
            break

    metadata = Metadata()
    if header_index < 0:
        return _read_two_column(lines, metadata, source_path)

    for line in lines[:header_index]:
        _collect_preamble(line, metadata)

    header = _split(lines[header_index])
    if len(header) < 2:
        raise FormatError(
            "the wave table needs an axis and one value column",
            format_name="avantes-ascii",
        )

    units: list[str] = []
    start = header_index + 1
    if start < len(lines):
        candidate = _split(lines[start])
        if candidate and not _is_number(candidate[0]):
            units = [part.strip() for part in candidate]
            start += 1

    axis_values: list[float] = []
    columns: list[list[float]] = [[] for _ in header[1:]]
    for number, line in enumerate(lines[start:], start=start + 1):
        parts = _split(line)
        if len(parts) != len(header):
            raise FormatError(
                f"line {number} has {len(parts)} cells but the header has {len(header)}",
                format_name="avantes-ascii",
            )
        numbers = []
        for part in parts:
            try:
                numbers.append(float(part))
            except ValueError as exc:
                raise FormatError(
                    f"cannot parse a number on line {number}",
                    format_name="avantes-ascii",
                ) from exc
        axis_values.append(numbers[0])
        for column, value in zip(columns, numbers[1:], strict=False):
            column.append(value)

    if not axis_values:
        raise FormatError("the wave table has no rows", format_name="avantes-ascii")

    x = np.asarray(axis_values, dtype=np.float64)
    if len(columns) == 1:
        y = np.asarray(columns[0], dtype=np.float64)
    else:
        y = np.column_stack([np.asarray(column, dtype=np.float64) for column in columns])

    metadata["avantes.columns"] = [part.strip() for part in header[1:]]
    if units:
        metadata["avantes.units"] = units
        metadata["x.unit"] = units[0].strip() or None

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="avantes-ascii",
        producer="Avantes AvaSoft",
        source_path=source_path,
        notes=("AvaSoft ASCII export",),
    )

    return Dataset(
        x=Axis(x, unit=metadata.get("x.unit"), label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _read_two_column(
    lines: list[str],
    metadata: Metadata,
    source_path: str | None,
) -> Dataset:
    """The .IRR layout: two whitespace separated columns."""
    axis_values: list[float] = []
    values: list[float] = []
    for number, line in enumerate(lines, start=1):
        parts = line.split()
        if len(parts) < 2:
            continue
        try:
            axis_values.append(float(parts[0]))
            values.append(float(parts[1]))
        except ValueError as exc:
            raise FormatError(
                f"cannot parse a number on line {number}",
                format_name="avantes-ascii",
            ) from exc

    if not values:
        raise FormatError("the export has no numeric rows", format_name="avantes-ascii")

    provenance = Provenance(
        format_name="avantes-ascii",
        producer="Avantes AvaSoft",
        source_path=source_path,
        notes=("AvaSoft irradiance trace",),
    )
    return Dataset(
        x=Axis(np.asarray(axis_values, dtype=np.float64), label="wavelength"),
        y=np.asarray(values, dtype=np.float64),
        metadata=metadata,
        provenance=provenance,
    )


def _collect_preamble(line: str, metadata: Metadata) -> None:
    """Keep a preamble line as metadata when it is a key/value pair."""
    if ":" in line:
        key, _, value = line.partition(":")
        key = key.strip().lower().replace(" ", "_")
        if key:
            metadata["avantes." + key] = value.strip()


def _split(line: str) -> list[str]:
    """Split a line on semicolons, then tabs, then whitespace."""
    if ";" in line:
        return [part.strip() for part in line.split(";")]
    if "\t" in line:
        return [part.strip() for part in line.split("\t")]
    return line.split()


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an AvaSoft ASCII export."""
    text = head.decode("utf-8", errors="replace")
    for line in text.splitlines()[:40]:
        if not line.strip():
            continue
        first = _split(line)[0].strip().lower()
        if first == WAVE_HEADER:
            return True
    return False
