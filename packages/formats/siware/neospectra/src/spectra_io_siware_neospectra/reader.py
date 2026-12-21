"""Read Si-Ware NeoSpectra CSV exports."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, Metadata, Provenance
from spectra_io.table import looks_like_axis_first, parse_axis_first_table

from ._matrix import looks_like_matrix, matrix_to_dataset, parse_matrix
from .constants import API_MARKERS, EXTENSIONS, MARKERS, METADATA_PREFIX, PRODUCER


def read_siware_neospectra(path: Path | str) -> Dataset:
    """Read a NeoSpectra CSV export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_siware_neospectra(text, source_path=str(path))


def parse_siware_neospectra(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a NeoSpectra CSV export."""
    if looks_like_matrix(text):
        table = parse_matrix(text, format_name="siware-neospectra")
        dataset = matrix_to_dataset(
            table,
            format_name="siware-neospectra",
            producer=PRODUCER,
            metadata_prefix=METADATA_PREFIX,
            source_path=source_path,
            notes=("NeoSpectra wide OSSL CSV",),
        )
        dataset.metadata["siware.variant"] = "ossl-wide-csv"
        return dataset
    return _parse_axis_first(text, source_path=source_path)


def _parse_axis_first(text: str, *, source_path: str | None) -> Dataset:
    table = parse_axis_first_table(text, format_name="siware-neospectra")
    y = table.values
    if y.shape[1] == 1:
        y = y[:, 0]
    x = table.axis
    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
    metadata = Metadata(table.metadata)
    metadata["siware.variant"] = "axis-first-csv"
    metadata["siware.columns"] = table.header[1:]
    metadata["x.unit"] = table.axis_unit
    provenance = Provenance(
        format_name="siware-neospectra",
        producer=PRODUCER,
        source_path=source_path,
        notes=("NeoSpectra axis-first CSV",),
    )
    return Dataset(
        x=Axis(np.asarray(x, dtype=np.float64), unit=table.axis_unit, label=table.axis_label),
        y=np.asarray(y, dtype=np.float64),
        metadata=metadata,
        provenance=provenance,
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a NeoSpectra / OSSL CSV export."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    lowered = text.lower()
    if any(marker in lowered for marker in API_MARKERS):
        return False
    if not any(marker in lowered for marker in MARKERS):
        return False
    return looks_like_matrix(text) or looks_like_axis_first(text)
