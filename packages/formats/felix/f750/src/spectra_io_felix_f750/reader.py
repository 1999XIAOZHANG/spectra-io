"""Read Felix Instruments F-750 DataViewer CSV exports."""

from __future__ import annotations

from pathlib import Path

from spectra_io import Dataset

from ._matrix import looks_like_matrix, matrix_to_dataset, parse_matrix, split_cells
from .constants import EXTENSIONS, HEADER_CELLS, MARKERS, METADATA_PREFIX, PRODUCER


def read_felix_f750(path: Path | str) -> Dataset:
    """Read a DataViewer CSV export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_felix_f750(text, source_path=str(path))


def parse_felix_f750(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a DataViewer CSV export."""
    table = parse_matrix(text, format_name="felix-f750")
    dataset = matrix_to_dataset(
        table,
        format_name="felix-f750",
        producer=PRODUCER,
        metadata_prefix=METADATA_PREFIX,
        source_path=source_path,
        notes=("F-750 DataViewer wide absorbance CSV",),
    )
    dataset.metadata["felix.variant"] = "dataviewer-wide-csv"
    return dataset


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a DataViewer CSV export."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    if not looks_like_matrix(text):
        return False
    lowered = text.lower()
    if any(marker in lowered for marker in MARKERS):
        return True
    return _has_header_cells(text)


def _has_header_cells(text: str) -> bool:
    for line in text.splitlines()[:30]:
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        cells = {cell.lower() for cell in split_cells(stripped)}
        if all(name in cells for name in HEADER_CELLS):
            return True
    return False
