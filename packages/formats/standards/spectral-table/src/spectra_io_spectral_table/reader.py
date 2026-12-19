"""Read axis-first spectral text tables into the canonical Dataset."""

from __future__ import annotations

from pathlib import Path

from spectra_io import Axis, Dataset, Provenance
from spectra_io.table import (
    TableData,
    looks_like_axis_first,
    parse_axis_first_table,
)

#: Label fragments that mark a column as a reflectance signal.
REFLECTANCE_LABELS = ("reflect", "refl", "r%")

#: Label fragments that mark a column as an absorbance signal.
ABSORBANCE_LABELS = ("absorb", "trans", "t%")

#: Label fragments that mark a column as raw detector counts.
COUNTS_LABELS = ("dn", "counts", "raw", "intensity", "signal")


def read_spectral_table(path: Path | str) -> Dataset:
    """Read an axis-first spectral table into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_spectral_table(text, source_path=str(path))


def parse_spectral_table(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of an axis-first spectral table."""
    table = parse_axis_first_table(text, format_name="spectral-table")
    return _to_dataset(table, source_path=source_path)


def _to_dataset(table: TableData, *, source_path: str | None) -> Dataset:
    """Turn a parsed table into the canonical Dataset."""
    x = table.axis
    y = table.values
    if y.shape[1] == 1:
        y = y[:, 0]

    metadata = table.metadata
    metadata["spectral_table.axis_label"] = table.axis_label
    metadata["spectral_table.columns"] = table.header[1:]
    metadata["spectral_table.signal_kinds"] = [signal_kind(name) for name in table.header[1:]]
    metadata["x.unit"] = table.axis_unit

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="spectral-table",
        producer="spectra-io",
        source_path=source_path,
        notes=("axis-first spectral text table",),
    )

    return Dataset(
        x=Axis(x, unit=table.axis_unit, label=table.axis_label),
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
    for fragment in ABSORBANCE_LABELS:
        if fragment in lowered:
            return "absorbance"
    for fragment in COUNTS_LABELS:
        if fragment in lowered:
            return "raw_counts"
    return "unknown"


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an axis-first spectral table."""
    text = head.decode("utf-8", errors="replace")
    return looks_like_axis_first(text, allow_headerless=suffix.lower() == ".csv")
