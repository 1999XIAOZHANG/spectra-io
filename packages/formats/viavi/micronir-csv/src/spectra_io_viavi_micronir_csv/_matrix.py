"""Private helpers for wide, one-spectrum-per-row text matrices.

The helper is deliberately local to each batch-A text plugin. The shared
``spectra_io.table`` module only parses axis-first tables and is a protected
contract, so a general matrix parser is proposed for core instead of being
added here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: A decimal number, including scientific notation.
NUMBER_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")

#: A literal wavelengths marker, for example ``Wavelengths:``.
WAVELENGTHS_RE = re.compile(r"^\s*wavelengths?\s*[:=]\s*(.*)$", re.IGNORECASE)

#: Minimum number of numeric spectral columns in a wide numeric-header matrix.
MIN_SPECTRAL_COLUMNS = 10

#: Minimum first wavelength of a plausible NIR/VIS spectral header.
MIN_FIRST_WAVELENGTH = 100.0

#: Labels that identify a sample identifier column.
ID_LABELS = (
    "",
    "id",
    "id.layer_uuid_txt",
    "sample",
    "sample id",
    "sample_id",
    "sample name",
    "sample_name",
    "name",
    "spectrum",
    "spectrum id",
)


@dataclass
class MatrixTable:
    """A parsed wide spectral matrix."""

    axis: np.ndarray
    rows: np.ndarray
    axis_label: str
    axis_unit: str | None
    preamble: Metadata
    sample_ids: list[str]
    target_names: list[str]
    target_values: np.ndarray
    spectral_labels: list[str]
    row_metadata: list[dict[str, str]]
    notes: list[str]

    @property
    def n_points(self) -> int:
        return int(self.axis.size)

    @property
    def n_series(self) -> int:
        return int(self.rows.shape[0])


def parse_matrix(text: str, *, format_name: str = "spectral-matrix") -> MatrixTable:
    """Parse a wide spectral matrix from text.

    Two layouts are supported: a ``Wavelengths:`` block followed by a
    ``p0``-style header, and a numeric-header matrix with an optional preamble.
    """
    lines = text.splitlines()
    marker = _find_wavelengths_marker(lines)
    if marker is not None:
        return _parse_wavelengths_block(lines, marker, format_name=format_name)
    return _parse_numeric_header(lines, format_name=format_name)


def looks_like_matrix(text: str) -> bool:
    """True when the text looks like a wide spectral matrix."""
    lines = text.splitlines()
    if _find_wavelengths_marker(lines) is not None:
        return True
    for line in lines:
        stripped = line.strip()
        if not stripped or _is_comment(stripped):
            continue
        cells = split_cells(stripped)
        run = _spectral_run(cells)
        if run is not None:
            return True
    return False


def split_cells(line: str) -> list[str]:
    """Split a line with the delimiter the line itself uses."""
    delimiter = detect_delimiter(line)
    if delimiter is None:
        return [part.strip().strip('"') for part in line.split()]
    return [part.strip().strip('"') for part in line.split(delimiter)]


def detect_delimiter(line: str) -> str | None:
    """Pick comma, semicolon or tab, whichever splits the line most."""
    counts = {",": line.count(","), ";": line.count(";"), "\t": line.count("\t")}
    delimiter, count = max(counts.items(), key=lambda item: item[1])
    if count == 0:
        return None
    return delimiter


def matrix_to_dataset(
    table: MatrixTable,
    *,
    format_name: str,
    producer: str | None,
    metadata_prefix: str,
    source_path: str | None = None,
    notes: tuple[str, ...] = (),
) -> Dataset:
    """Turn a parsed matrix into the canonical Dataset."""
    x = np.asarray(table.axis, dtype=np.float64)
    rows = np.asarray(table.rows, dtype=np.float64)
    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        rows = rows[:, ::-1].copy()
    if rows.shape[1] != x.size:
        raise FormatError(
            "the spectral row width does not match the axis length",
            format_name=format_name,
        )

    y = rows.T
    if y.shape[1] == 1:
        y = y[:, 0]

    metadata = Metadata(table.preamble)
    metadata[f"{metadata_prefix}.spectral_columns"] = list(table.spectral_labels)
    metadata[f"{metadata_prefix}.axis_label"] = table.axis_label
    metadata[f"{metadata_prefix}.rows"] = table.n_series
    metadata["x.unit"] = table.axis_unit
    if any(table.sample_ids):
        metadata["sample_id"] = list(table.sample_ids)
    if table.target_names:
        metadata["targets"] = {
            name: [float(value) for value in column]
            for name, column in zip(table.target_names, table.target_values.T, strict=False)
        }
        for name, column in zip(table.target_names, table.target_values.T, strict=False):
            metadata[f"target.{name}"] = [float(value) for value in column]
    if table.row_metadata:
        metadata[f"{metadata_prefix}.row_metadata"] = table.row_metadata

    all_notes = [f"{format_name} wide matrix", *notes, *table.notes]
    provenance = Provenance(
        format_name=format_name,
        producer=producer,
        source_path=source_path,
        notes=tuple(all_notes),
    )
    return Dataset(
        x=Axis(x, unit=table.axis_unit, label=table.axis_label),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _parse_wavelengths_block(
    lines: list[str],
    marker: int,
    *,
    format_name: str,
) -> MatrixTable:
    """Parse the ``Wavelengths:`` variant."""
    preamble = _preamble(lines[:marker])
    match = WAVELENGTHS_RE.match(lines[marker])
    assert match is not None
    rest = match.group(1).strip()
    index = marker + 1

    if rest:
        axis = _numbers(split_cells(rest), format_name=format_name, line=marker + 1)
    else:
        index, axis = _next_numeric_axis(lines, index, format_name=format_name)

    index, labels = _next_spectral_header(lines, index, axis.size)
    rows: list[np.ndarray] = []
    sample_ids: list[str] = []
    notes: list[str] = []
    for number, line in enumerate(lines[index:], start=index + 1):
        stripped = line.strip()
        if not stripped or _is_comment(stripped):
            continue
        cells = split_cells(stripped)
        if len(cells) == axis.size + 1 and not _is_number(cells[0]):
            sample_ids.append(cells[0])
            cells = cells[1:]
        else:
            sample_ids.append("")
        if len(cells) != axis.size:
            notes.append(f"skipped line {number}: expected {axis.size} cells, got {len(cells)}")
            if sample_ids:
                sample_ids.pop()
            continue
        try:
            rows.append(np.asarray([float(cell) for cell in cells], dtype=np.float64))
        except ValueError as exc:
            raise FormatError(
                f"line {number} has a non numeric spectral cell",
                format_name=format_name,
            ) from exc

    if not rows:
        raise FormatError("the Wavelengths block has no spectra", format_name=format_name)

    return MatrixTable(
        axis=axis,
        rows=np.vstack(rows),
        axis_label="wavelength",
        axis_unit=_axis_unit("wavelength", axis),
        preamble=preamble,
        sample_ids=sample_ids,
        target_names=[],
        target_values=np.zeros((len(rows), 0), dtype=np.float64),
        spectral_labels=labels,
        row_metadata=[{} for _ in rows],
        notes=notes,
    )


def _parse_numeric_header(lines: list[str], *, format_name: str) -> MatrixTable:
    """Parse a numeric-header matrix with an optional metadata preamble."""
    preamble: Metadata = Metadata()
    header_index = -1
    header: list[str] = []
    run: tuple[int, int] | None = None

    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or _is_comment(stripped):
            continue
        cells = split_cells(stripped)
        candidate = _spectral_run(cells)
        if candidate is not None:
            header_index = index
            header = cells
            run = candidate
            break
        _collect_preamble(stripped, preamble)

    if header_index < 0 or run is None:
        raise FormatError("no spectral matrix header found", format_name=format_name)

    start, stop = run
    axis_cells = header[start:stop]
    axis = np.asarray([float(cell) for cell in axis_cells], dtype=np.float64)
    lead_labels = header[:start]
    spectral_labels = header[start:stop]
    width = len(header)

    rows: list[np.ndarray] = []
    sample_ids: list[str] = []
    row_metadata: list[dict[str, str]] = []
    target_columns: list[list[float]] = [[] for _ in lead_labels]
    notes: list[str] = []

    for number, line in enumerate(lines[header_index + 1 :], start=header_index + 2):
        stripped = line.strip()
        if not stripped or _is_comment(stripped):
            continue
        cells = split_cells(stripped)
        if len(cells) < width:
            cells = cells + [""] * (width - len(cells))
        elif len(cells) > width:
            cells = cells[:width]
        spectral_cells = cells[start:stop]
        try:
            row = np.asarray(
                [float(cell) if cell else float("nan") for cell in spectral_cells],
                dtype=np.float64,
            )
        except ValueError as exc:
            raise FormatError(
                f"line {number} has a non numeric spectral cell",
                format_name=format_name,
            ) from exc
        rows.append(row)

        identifier = ""
        row_meta: dict[str, str] = {}
        for column, label in enumerate(lead_labels):
            value = cells[column]
            lowered = label.strip().lower()
            if lowered in ID_LABELS and not identifier:
                identifier = value
                continue
            if _is_number(value):
                try:
                    target_columns[column].append(float(value))
                except ValueError:
                    target_columns[column].append(float("nan"))
            else:
                target_columns[column].append(float("nan"))
                if value:
                    row_meta[label.strip() or f"column{column}"] = value
        sample_ids.append(identifier or str(len(rows) - 1))
        row_metadata.append(row_meta)

    if not rows:
        raise FormatError("the spectral matrix has no data rows", format_name=format_name)

    target_names: list[str] = []
    target_values: list[list[float]] = []
    for column, label in enumerate(lead_labels):
        name = label.strip()
        if not name or name.lower() in ID_LABELS:
            continue
        values = target_columns[column]
        if not np.any(np.isfinite(np.asarray(values, dtype=np.float64))):
            continue
        target_names.append(name)
        target_values.append(values)

    unit = _axis_unit(spectral_labels[0] if spectral_labels else "", axis)
    label = "wavelength" if unit in ("nm", "um") else "x"
    return MatrixTable(
        axis=axis,
        rows=np.vstack(rows),
        axis_label=label,
        axis_unit=unit,
        preamble=preamble,
        sample_ids=sample_ids,
        target_names=target_names,
        target_values=(
            np.asarray(target_values, dtype=np.float64).T
            if target_values
            else np.zeros((len(rows), 0), dtype=np.float64)
        ),
        spectral_labels=spectral_labels,
        row_metadata=row_metadata,
        notes=notes,
    )


def _find_wavelengths_marker(lines: list[str]) -> int | None:
    for index, line in enumerate(lines):
        if WAVELENGTHS_RE.match(line):
            return index
    return None


def _next_numeric_axis(
    lines: list[str],
    start: int,
    *,
    format_name: str,
) -> tuple[int, np.ndarray]:
    for index in range(start, len(lines)):
        stripped = lines[index].strip()
        if not stripped or _is_comment(stripped):
            continue
        cells = split_cells(stripped)
        try:
            values = [float(cell) for cell in cells if cell]
        except ValueError as exc:
            raise FormatError(
                f"line {index + 1} is not a numeric wavelength axis",
                format_name=format_name,
            ) from exc
        if not values:
            continue
        return index + 1, np.asarray(values, dtype=np.float64)
    raise FormatError("the Wavelengths marker has no axis", format_name=format_name)


def _next_spectral_header(
    lines: list[str],
    start: int,
    axis_size: int,
) -> tuple[int, list[str]]:
    for index in range(start, len(lines)):
        stripped = lines[index].strip()
        if not stripped or _is_comment(stripped):
            continue
        cells = split_cells(stripped)
        if len(cells) == axis_size and not all(_is_number(cell) for cell in cells):
            return index + 1, cells
        return index, [f"p{position}" for position in range(axis_size)]
    return start, [f"p{position}" for position in range(axis_size)]


def _spectral_run(cells: list[str]) -> tuple[int, int] | None:
    """Find a long ascending numeric run at the end of a header row."""
    if len(cells) < MIN_SPECTRAL_COLUMNS:
        return None
    best: tuple[int, int] | None = None
    start: int | None = None
    for index, cell in enumerate(cells):
        if _is_number(cell):
            if start is None:
                start = index
        else:
            if start is not None:
                candidate = (start, index)
                if _is_spectral_run(cells, candidate):
                    best = candidate
                start = None
    if start is not None:
        candidate = (start, len(cells))
        if _is_spectral_run(cells, candidate):
            best = candidate
    return best


def _is_spectral_run(cells: list[str], run: tuple[int, int]) -> bool:
    start, stop = run
    if stop - start < MIN_SPECTRAL_COLUMNS:
        return False
    values = [float(cell) for cell in cells[start:stop]]
    if values[0] < MIN_FIRST_WAVELENGTH:
        return False
    return all(left < right for left, right in zip(values, values[1:], strict=False))


def _numbers(cells: list[str], *, format_name: str, line: int) -> np.ndarray:
    try:
        values = [float(cell) for cell in cells if cell]
    except ValueError as exc:
        raise FormatError(
            f"line {line} has a non numeric wavelength axis",
            format_name=format_name,
        ) from exc
    if not values:
        raise FormatError(f"line {line} has no wavelength values", format_name=format_name)
    return np.asarray(values, dtype=np.float64)


def _preamble(lines: list[str]) -> Metadata:
    metadata = Metadata()
    for line in lines:
        stripped = line.strip()
        if stripped:
            _collect_preamble(stripped, metadata)
    return metadata


def _collect_preamble(line: str, metadata: Metadata) -> None:
    body = line.lstrip("#;").strip()
    if ":" in body:
        key, _, value = body.partition(":")
    elif "=" in body:
        key, _, value = body.partition("=")
    else:
        return
    key = key.strip().lower().replace(" ", "_")
    if key:
        metadata[key] = value.strip()


def _axis_unit(label: str, values: np.ndarray) -> str | None:
    lowered = label.strip().lower()
    if "cm-1" in lowered or "cm^-1" in lowered or "wavenumber" in lowered:
        return "cm-1"
    if "micron" in lowered or lowered.endswith("_um"):
        return "um"
    if "nm" in lowered or "wavelength" in lowered:
        return "nm"
    finite = values[np.isfinite(values)]
    if finite.size and float(finite.min()) >= MIN_FIRST_WAVELENGTH:
        return "nm"
    return None


def _is_comment(line: str) -> bool:
    return line.startswith(("#", ";"))


def _is_number(text: str) -> bool:
    return bool(NUMBER_RE.match(text.strip().strip('"')))
