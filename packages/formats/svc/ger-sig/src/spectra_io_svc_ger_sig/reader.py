"""Read Spectra Vista / GER SIG ASCII exports."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    COLUMNS,
    DATA_MARKER,
    EXTENSIONS,
    HEADER_MARKER,
    METADATA_PREFIX,
    PRODUCER,
    X_UNIT,
)

#: A header line is ``key=value`` or ``key: value``.
PAIR_RE = re.compile(r"^\s*([^:=]+?)\s*[:=]\s*(.*)$")

#: A bracketed numeric factor triplet, as written by SVC firmware.
FACTORS_RE = re.compile(r"\[\s*([^\]]+)\]")


def read_svc_ger_sig(path: Path | str) -> Dataset:
    """Read a SIG file into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_svc_ger_sig(text, source_path=str(path))


def parse_svc_ger_sig(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a SIG file."""
    lines = text.splitlines()
    if not any(HEADER_MARKER in line.lower() for line in lines[:10]):
        raise FormatError("the SIG header banner is missing", format_name="svc-ger-sig")

    metadata = Metadata()
    data_index = -1
    first_data = ""
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.lower().startswith(DATA_MARKER):
            data_index = index
            first_data = stripped[len(DATA_MARKER) :].strip()
            break
        if stripped:
            _collect_header(stripped, metadata)
    if data_index < 0:
        raise FormatError("the SIG data= block is missing", format_name="svc-ger-sig")

    rows: list[list[float]] = []
    if first_data:
        rows.append(_parse_row(first_data, data_index + 1))
    for number, line in enumerate(lines[data_index + 1 :], start=data_index + 2):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        rows.append(_parse_row(stripped, number))
    if not rows:
        raise FormatError("the SIG data block has no rows", format_name="svc-ger-sig")

    values = np.asarray(rows, dtype=np.float64)
    wavelength = values[:, 0]
    if not np.all(np.isfinite(wavelength)):
        raise FormatError("the SIG wavelength column is not finite", format_name="svc-ger-sig")
    if wavelength.size > 1 and not np.all(np.diff(wavelength) > 0):
        raise FormatError(
            "the SIG wavelength column is not strictly increasing",
            format_name="svc-ger-sig",
        )

    axis = Axis(wavelength, unit=X_UNIT, label="wavelength")
    signals = (
        Signal(
            values=values[:, 3],
            dims=("x",),
            coords={"x": axis},
            role="sample",
            name="reflectance",
        ),
        Signal(
            values=values[:, 2],
            dims=("x",),
            coords={"x": axis},
            role="sample",
            name="target",
        ),
        Signal(
            values=values[:, 1],
            dims=("x",),
            coords={"x": axis},
            role="reference",
            name="reference",
        ),
    )

    metadata["x.unit"] = X_UNIT
    metadata["svc.columns"] = list(COLUMNS)
    metadata["svc.signals"] = ["reflectance", "target", "reference"]
    provenance = Provenance(
        format_name="svc-ger-sig",
        producer=PRODUCER,
        source_path=source_path,
        notes=("Spectra Vista / GER SIG ASCII export",),
    )
    return Dataset(
        signals=signals,
        primary=0,
        metadata=metadata,
        provenance=provenance,
    )


def _parse_row(line: str, number: int) -> list[float]:
    parts = line.replace("\t", " ").split()
    if len(parts) != len(COLUMNS):
        raise FormatError(
            f"line {number} has {len(parts)} columns, expected {len(COLUMNS)}",
            format_name="svc-ger-sig",
        )
    try:
        return [float(part) for part in parts]
    except ValueError as exc:
        raise FormatError(
            f"line {number} has a non numeric data cell",
            format_name="svc-ger-sig",
        ) from exc


def _collect_header(line: str, metadata: Metadata) -> None:
    match = PAIR_RE.match(line)
    if not match:
        return
    key = match.group(1).strip().lower().replace(" ", "_")
    value = match.group(2).strip()
    if not key:
        return
    metadata[f"{METADATA_PREFIX}.{key}"] = value
    if key == "units" and value:
        metadata["svc.source_units"] = value
    elif key == "factors":
        factors = _factors(value)
        if factors:
            metadata["svc.radiometric_factors"] = factors
    elif key == "hi":
        metadata["svc.instrument"] = value


def _factors(value: str) -> list[float]:
    match = FACTORS_RE.search(value)
    if not match:
        return []
    factors: list[float] = []
    for part in match.group(1).split(","):
        try:
            factors.append(float(part.strip()))
        except ValueError:
            return []
    return factors


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a SIG file."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    return HEADER_MARKER in text.lower()
