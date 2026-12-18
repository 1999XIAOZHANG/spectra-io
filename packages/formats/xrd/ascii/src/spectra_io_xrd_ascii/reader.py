"""Read XRD ASCII exports into the canonical Dataset.

The parser never assumes a layout from the suffix alone. It first splits the
text into header and data, then decides what the columns mean:

- a header that names the angle column wins;
- a headerless file is only accepted when the columns pass the structural
  probe in :func:`detect` (dense, monotonic, inside the 2theta range).
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    AXIS_LABELS,
    COLUMN_SEPARATORS,
    COUNTS_LABELS,
    D_SPACING_LABELS,
    EXTENSIONS,
    HEADER_LINE_LIMIT,
    MIN_POINTS,
    MIN_TWO_THETA_SPAN,
    RAS_DATA_END,
    RAS_DATA_START,
    RAS_HEADER_END,
    RAS_HEADER_START,
    TWO_THETA_RANGE,
    UXD_AXIS_KEYS,
    UXD_COUNTS_KEYS,
    UXD_RECORD_PREFIX,
)

#: Column separators plus plain whitespace, so ``5.0,120`` and ``5.0 120`` work.
_SPLIT = re.compile("[" + re.escape("".join(COLUMN_SEPARATORS)) + r"\s]+")


def read_xrd_ascii(path: Path | str) -> Dataset:
    """Read one XRD ASCII export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse_xrd_ascii(text, suffix=path.suffix.lower(), source_path=str(path))


def parse_xrd_ascii(text: str, *, suffix: str = ".xy", source_path: str | None = None) -> Dataset:
    """Parse the text of an XRD ASCII export."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise _reject("the file is empty")

    if suffix == ".ras":
        header, blocks = _parse_ras(lines)
        if not blocks:
            # Detection is content-first: a ``.ras`` name does not guarantee
            # Rigaku records, so a plain numeric table must still read.
            header, blocks = _parse_columns(lines, suffix=suffix)
    else:
        header, blocks = _parse_columns(lines, suffix=suffix)

    if not blocks:
        raise _reject("no numeric angle/intensity table was found")

    signals: list[Signal] = []
    for index, rows in enumerate(blocks):
        signals.extend(_signals_from_rows(rows, header, suffix, index, len(blocks)))

    metadata = _metadata(header, suffix, len(blocks), len(signals))
    provenance = Provenance(
        format_name="xrd-ascii",
        producer=_producer(suffix),
        source_path=source_path,
        notes=("XRD ASCII export",),
    )
    return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an XRD ASCII export under this suffix.

    The suffix is part of the evidence on purpose: the generic table readers
    own ``.csv``/``.txt``, and this plugin must never take a table away from
    them. Within the four XRD suffixes the decision is made from content.
    """
    suffix = suffix.lower()
    if suffix not in EXTENSIONS:
        return False

    text = head.decode("utf-8", errors="replace")
    if suffix == ".ras":
        return RAS_HEADER_START in text or RAS_DATA_START in text

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if suffix == ".uxd":
        return _looks_like_uxd(lines)
    return _looks_like_xy(lines)


def _reject(reason: str) -> FormatError:
    return FormatError(
        f"{reason}; the xrd-ascii reader only accepts numeric angle/intensity text "
        "exports (.xy/.xye/.ras/.uxd). Export the pattern as two numeric columns "
        "(2theta, counts) or as a delimited table for the CSV reader.",
        format_name="xrd-ascii",
    )


def _producer(suffix: str) -> str:
    if suffix == ".ras":
        return "Rigaku"
    if suffix == ".uxd":
        return "Bruker AXS (DIFFRAC)"
    return "XRD ASCII export"


def _numeric_row(line: str) -> list[float] | None:
    """The floats of one data row, or None when the line is not numeric."""
    parts = [part for part in _SPLIT.split(line) if part]
    if len(parts) < 2:
        return None
    values: list[float] = []
    for part in parts:
        try:
            values.append(float(part))
        except ValueError:
            return None
    return values


def _looks_like_uxd(lines: list[str]) -> bool:
    """True when the head carries DIFFRAC ``_`` header records."""
    for line in lines[:HEADER_LINE_LIMIT]:
        lowered = line.lower()
        if lowered.startswith("[fileheader]"):
            return True
        if not line.startswith(UXD_RECORD_PREFIX):
            continue
        if lowered.startswith(UXD_AXIS_KEYS) or lowered.startswith(UXD_COUNTS_KEYS):
            return True
    return False


def _looks_like_xy(lines: list[str]) -> bool:
    """True when a .xy/.xye head is a headered or headerless XRD pattern."""
    header: list[str] = []
    rows: list[list[float]] = []
    data_started = False

    for line in lines[: HEADER_LINE_LIMIT * 4]:
        row = _numeric_row(line)
        if row is None:
            if data_started:
                continue
            if len(header) < HEADER_LINE_LIMIT:
                header.append(line)
            continue
        data_started = True
        rows.append(row)

    if header:
        text = " ".join(header).lower()
        has_axis = any(label in text for label in AXIS_LABELS)
        has_d = any(label in text for label in D_SPACING_LABELS)
        return has_axis or has_d

    return _structural_probe(rows)


def _structural_probe(rows: list[list[float]]) -> bool:
    """Dense, monotonic, inside the 2theta range: a headerless pattern."""
    if len(rows) < MIN_POINTS:
        return False
    width = len(rows[0])
    if width not in (2, 3) or any(len(row) != width for row in rows):
        return False

    axis = np.asarray([row[0] for row in rows], dtype=np.float64)
    counts = np.asarray([row[1] for row in rows], dtype=np.float64)
    if not np.all(np.isfinite(axis)) or not np.all(np.isfinite(counts)):
        return False
    if np.any(np.diff(axis) <= 0):
        return False
    low, high = TWO_THETA_RANGE
    if axis[0] < low or axis[-1] > high:
        return False
    if axis[-1] - axis[0] < MIN_TWO_THETA_SPAN:
        return False
    return bool(np.all(counts >= 0))


def _parse_ras(lines: list[str]) -> tuple[dict[str, object], list[list[list[float]]]]:
    """Split a Rigaku RAS file into its header keywords and data blocks."""
    header: dict[str, object] = {}
    blocks: list[list[list[float]]] = []
    current: list[list[float]] | None = None
    in_header = False

    for line in lines:
        if line == RAS_HEADER_START:
            in_header = True
            continue
        if line == RAS_HEADER_END:
            in_header = False
            continue
        if line == RAS_DATA_START:
            current = []
            blocks.append(current)
            continue
        if line == RAS_DATA_END:
            current = None
            continue
        if line.startswith("*"):
            key, value = _ras_keyword(line)
            if key:
                header[key] = value
            continue
        if in_header:
            continue
        if current is not None:
            row = _numeric_row(line)
            if row is not None:
                current.append(row)

    return header, [block for block in blocks if block]


def _ras_keyword(line: str) -> tuple[str, str]:
    end = line.find("*", 1)
    if end <= 1:
        return "", ""
    key = line[1:end].strip().upper()
    value = line[end + 1 :].strip().strip('"')
    return key, value


def _parse_columns(
    lines: list[str], *, suffix: str
) -> tuple[dict[str, object], list[list[list[float]]]]:
    """Split a .xy/.xye/.uxd file into header lines and one data table."""
    header: list[str] = []
    rows: list[list[float]] = []
    data_started = False

    for line in lines:
        row = _numeric_row(line)
        if row is None:
            if not data_started and len(header) < HEADER_LINE_LIMIT:
                header.append(line)
            continue
        data_started = True
        rows.append(row)

    return {"lines": header, "suffix": suffix}, [rows] if rows else []


def _header_text(header: dict[str, object]) -> str:
    lines = header.get("lines")
    if isinstance(lines, list):
        return " ".join(str(line) for line in lines).lower()
    return " ".join(f"{key} {value}" for key, value in header.items()).lower()


def _axis_kind(header: dict[str, object]) -> tuple[str, str]:
    """The axis label and unit inferred from the header, or the XRD default."""
    text = _header_text(header)
    if any(label in text for label in D_SPACING_LABELS):
        return "d-spacing", "angstrom"
    if "2theta" in text or "2-theta" in text or "2θ" in text or "2 theta" in text:
        return "2Theta", "deg"
    if "theta" in text or "angle" in text:
        return "Theta", "deg"
    return "2Theta", "deg"


def _signals_from_rows(
    rows: list[list[float]],
    header: dict[str, object],
    suffix: str,
    index: int,
    block_count: int,
) -> list[Signal]:
    """Turn one data block into one signal (plus the esd signal when present)."""
    if len(rows) < MIN_POINTS:
        raise _reject(
            f"only {len(rows)} data rows were found; a diffraction pattern needs at "
            f"least {MIN_POINTS}"
        )
    width = len(rows[0])
    if width not in (2, 3) or any(len(row) != width for row in rows):
        raise _reject("the data rows do not all have 2 or 3 numeric columns")

    data = np.asarray(rows, dtype=np.float64)
    if not np.all(np.isfinite(data)):
        raise _reject("the data table contains a non-finite value")

    axis = data[:, 0]
    counts = data[:, 1]
    esd = data[:, 2] if width == 3 else None

    if not np.all(np.diff(axis) > 0):
        if np.all(np.diff(axis) < 0):
            axis = axis[::-1].copy()
            counts = counts[::-1].copy()
            esd = esd[::-1].copy() if esd is not None else None
        else:
            raise _reject("the angle column is not monotonic")

    label, unit = _axis_kind(header)
    name = f"scan {index + 1}" if block_count > 1 else None
    signals = [
        Signal(
            values=counts,
            dims=("x",),
            coords={"x": Axis(axis, unit=unit, label=label)},
            role="sample",
            name=name,
        )
    ]
    if esd is not None:
        signals.append(
            Signal(
                values=esd,
                dims=("x",),
                coords={"x": Axis(axis, unit=unit, label=label)},
                role="unknown",
                name="esd" if name is None else f"{name} esd",
            )
        )
    return signals


def _metadata(
    header: dict[str, object], suffix: str, block_count: int, signal_count: int
) -> Metadata:
    metadata = Metadata()
    label, unit = _axis_kind(header)
    metadata["x.label"] = label
    metadata["x.unit"] = unit
    metadata["y.label"] = "counts"
    metadata["xrd.variant"] = suffix.lstrip(".")
    metadata["xrd.blocks"] = block_count
    metadata["xrd.signals"] = signal_count
    metadata["xrd.esd"] = signal_count > block_count
    metadata["xrd.confidence"] = "reported"
    metadata["xrd.synthetic_only"] = True

    lines = header.get("lines")
    if isinstance(lines, list):
        if lines:
            metadata["xrd.header"] = list(lines)
    else:
        metadata["xrd.header"] = {
            str(key): value for key, value in header.items() if key != "lines"
        }
        if "MEAS_SCAN_AXIS_X" in header:
            metadata["xrd.scan_axis"] = header["MEAS_SCAN_AXIS_X"]
        if "MEAS_SCAN_START" in header:
            metadata["xrd.scan_start"] = header["MEAS_SCAN_START"]
        if "MEAS_SCAN_STEP" in header:
            metadata["xrd.scan_step"] = header["MEAS_SCAN_STEP"]

    for fragment in COUNTS_LABELS:
        if fragment in _header_text(header):
            metadata["y.label"] = fragment
            break
    return metadata
