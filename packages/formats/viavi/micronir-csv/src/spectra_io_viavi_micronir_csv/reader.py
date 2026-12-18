"""Read VIAVI MicroNIR CSV spectral exports."""

from __future__ import annotations

from pathlib import Path

from spectra_io import Dataset

from ._matrix import looks_like_matrix, matrix_to_dataset, parse_matrix
from .constants import EXTENSIONS, MARKERS, METADATA_PREFIX, PRODUCER


def read_viavi_micronir_csv(path: Path | str) -> Dataset:
    """Read a MicroNIR CSV export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_viavi_micronir_csv(text, source_path=str(path))


def parse_viavi_micronir_csv(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a MicroNIR CSV export."""
    table = parse_matrix(text, format_name="viavi-micronir-csv")
    dataset = matrix_to_dataset(
        table,
        format_name="viavi-micronir-csv",
        producer=PRODUCER,
        metadata_prefix=METADATA_PREFIX,
        source_path=source_path,
        notes=("MicroNIR CSV spectral matrix export",),
    )
    dataset.metadata["viavi.variant"] = "csv-matrix"
    return dataset


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a MicroNIR CSV export."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    if not any(marker in text.lower() for marker in MARKERS):
        return False
    return looks_like_matrix(text)
