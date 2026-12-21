"""Read Ocean Optics / Ocean Insight ASCII exports."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    DATA_END,
    DATA_START,
    EXTENSIONS,
    JAZ_COLUMNS,
    MARKERS,
    METADATA_PREFIX,
    PRODUCER,
    SIGNAL_KINDS,
)

#: The begin marker and its label.
BEGIN_RE = re.compile(r">>>>>Begin\s+(.*?)\s*Data<<<<<", re.IGNORECASE)

#: Suffixes that can hold a headerless two-column trace.
HEADERLESS_SUFFIXES = (".transmission", ".jaz", ".jazirrad")


def read_ocean_optics_text(path: Path | str) -> Dataset:
    """Read an Ocean Optics ASCII export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_ocean_optics_text(text, source_path=str(path), suffix=path.suffix.lower())


def parse_ocean_optics_text(
    text: str,
    *,
    source_path: str | None = None,
    suffix: str = "",
) -> Dataset:
    """Parse the text of an Ocean Optics ASCII export."""
    lines = text.splitlines()
    start_index = -1
    label = ""
    for index, line in enumerate(lines):
        match = BEGIN_RE.search(line)
        if match:
            start_index = index
            label = match.group(1).strip()
            break
    if start_index < 0:
        if suffix in HEADERLESS_SUFFIXES:
            return _parse_headerless(lines, source_path=source_path, suffix=suffix)
        raise FormatError("the Ocean Optics data block is missing", format_name="ocean-optics-text")

    metadata = Metadata()
    for line in lines[:start_index]:
        _collect_preamble(line, metadata)

    rows: list[list[float]] = []
    for number, line in enumerate(lines[start_index + 1 :], start=start_index + 2):
        stripped = line.strip()
        if not stripped or stripped.startswith(DATA_END):
            if stripped.startswith(DATA_END):
                break
            continue
        if stripped.startswith(("#", ";")):
            continue
        cells = _split(stripped)
        if len(cells) < 2:
            continue
        try:
            rows.append([float(cell) for cell in cells])
        except ValueError as exc:
            raise FormatError(
                f"line {number} has a non numeric data cell",
                format_name="ocean-optics-text",
            ) from exc
    if not rows:
        raise FormatError("the Ocean Optics data block is empty", format_name="ocean-optics-text")

    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise FormatError(
            "the Ocean Optics data rows have different widths",
            format_name="ocean-optics-text",
        )
    values = np.asarray(rows, dtype=np.float64)
    x = values[:, 0]
    if x.size > 1 and not np.all(np.diff(x) > 0):
        raise FormatError(
            "the Ocean Optics wavelength column is not strictly increasing",
            format_name="ocean-optics-text",
        )

    axis = Axis(x, unit="nm", label="wavelength")
    metadata["x.unit"] = "nm"
    metadata[f"{METADATA_PREFIX}.data_label"] = label
    metadata[f"{METADATA_PREFIX}.columns"] = width

    if width >= JAZ_COLUMNS:
        dataset = _jaz_dataset(
            values,
            axis,
            metadata,
            label,
            source_path,
            absolute_irradiance="jaz absolute irradiance" in text.lower(),
        )
    elif width == 2:
        kind = _signal_kind(label)
        metadata[f"{METADATA_PREFIX}.signal_kind"] = kind
        metadata[f"{METADATA_PREFIX}.variant"] = "two-column"
        dataset = Dataset.from_signals(
            (
                Signal(
                    values=values[:, 1],
                    dims=("x",),
                    coords={"x": axis},
                    role=ROLE_SAMPLE,
                    name=kind,
                ),
            ),
            metadata=metadata,
            provenance=_provenance(source_path, "two-column ASCII export"),
        )
    else:
        kind = _signal_kind(label)
        metadata[f"{METADATA_PREFIX}.signal_kind"] = kind
        metadata[f"{METADATA_PREFIX}.variant"] = "multi-column"
        dataset = Dataset(
            signals=(
                Signal(
                    values=np.column_stack(
                        [values[:, index] for index in range(1, width)]
                    ),
                    dims=("x", "series"),
                    coords={
                        "x": axis,
                        "series": Axis(
                            np.arange(width - 1, dtype=np.float64), label="series"
                        ),
                    },
                    role=ROLE_SAMPLE,
                    name=kind,
                ),
            ),
            metadata=metadata,
            provenance=_provenance(source_path, "multi-column ASCII export"),
            _z_explicit=False,
        )
    return dataset


def _jaz_dataset(
    values: np.ndarray,
    axis: Axis,
    metadata: Metadata,
    label: str,
    source_path: str | None,
    *,
    absolute_irradiance: bool = False,
) -> Dataset:
    """Map W/D/R/S/P columns to named signals."""
    processed_kind = _signal_kind(label)
    if absolute_irradiance:
        processed_kind = "irradiance"
    metadata[f"{METADATA_PREFIX}.signal_kind"] = processed_kind
    metadata[f"{METADATA_PREFIX}.variant"] = "jaz-multichannel"
    metadata[f"{METADATA_PREFIX}.jaz_columns"] = [
        "wavelength",
        "dark",
        "reference",
        "sample",
        "processed",
    ]
    signals = (
        Signal(
            values=values[:, 4],
            dims=("x",),
            coords={"x": axis},
            role="sample",
            name=processed_kind,
        ),
        Signal(
            values=values[:, 3],
            dims=("x",),
            coords={"x": axis},
            role="sample",
            name="sample",
        ),
        Signal(
            values=values[:, 2],
            dims=("x",),
            coords={"x": axis},
            role="reference",
            name="white_reference",
        ),
        Signal(
            values=values[:, 1],
            dims=("x",),
            coords={"x": axis},
            role="reference",
            name="dark_reference",
        ),
    )
    return Dataset(
        signals=signals,
        primary=0,
        metadata=metadata,
        provenance=_provenance(source_path, "Jaz multichannel ASCII export"),
    )


def _parse_headerless(
    lines: list[str],
    *,
    source_path: str | None,
    suffix: str,
) -> Dataset:
    rows: list[tuple[float, float]] = []
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        cells = _split(stripped)
        if len(cells) != 2:
            continue
        try:
            rows.append((float(cells[0]), float(cells[1])))
        except ValueError as exc:
            raise FormatError(
                f"line {number} has a non numeric data cell",
                format_name="ocean-optics-text",
            ) from exc
    if not rows:
        raise FormatError("the headerless export has no rows", format_name="ocean-optics-text")
    values = np.asarray(rows, dtype=np.float64)
    metadata = Metadata()
    metadata["x.unit"] = "nm"
    metadata[f"{METADATA_PREFIX}.variant"] = "headerless-two-column"
    kind = "transmittance" if suffix == ".transmission" else "processed"
    metadata[f"{METADATA_PREFIX}.signal_kind"] = kind
    return Dataset.from_signals(
        (
            Signal(
                values=values[:, 1],
                dims=("x",),
                coords={"x": Axis(values[:, 0], unit="nm", label="wavelength")},
                role=ROLE_SAMPLE,
                name=kind,
            ),
        ),
        metadata=metadata,
        provenance=_provenance(source_path, "headerless two-column export"),
    )


def _provenance(source_path: str | None, note: str) -> Provenance:
    return Provenance(
        format_name="ocean-optics-text",
        producer=PRODUCER,
        source_path=source_path,
        notes=(f"Ocean Optics {note}",),
    )


def _collect_preamble(line: str, metadata: Metadata) -> None:
    stripped = line.strip()
    if not stripped or DATA_START in stripped:
        return
    if ":" in stripped:
        key, _, value = stripped.partition(":")
    elif "\t" in stripped:
        key, _, value = stripped.partition("\t")
    else:
        return
    key = key.strip().lower().replace(" ", "_").replace("(", "").replace(")", "")
    if key:
        metadata[f"{METADATA_PREFIX}.{key}"] = value.strip()


def _signal_kind(label: str) -> str:
    lowered = label.lower()
    for fragment, kind in SIGNAL_KINDS:
        if fragment in lowered:
            return kind
    return "processed"


def _split(line: str) -> list[str]:
    if "," in line:
        return [cell.strip() for cell in line.split(",") if cell.strip()]
    if "\t" in line:
        return [cell.strip() for cell in line.split("\t") if cell.strip()]
    return line.split()


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an Ocean Optics ASCII export."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    lowered = text.lower()
    if any(marker in lowered for marker in MARKERS):
        return True
    if suffix in HEADERLESS_SUFFIXES and DATA_START not in text:
        for line in text.splitlines()[:10]:
            cells = _split(line.strip())
            if len(cells) == 2:
                return True
    return False
