"""Read FOSS WinISI / ISIscan text exports.

Only the text and CSV interchange is covered. The native ``.cal`` / ``.nir``
container is a separate plugin package.
"""

from __future__ import annotations

from pathlib import Path

from spectra_io import Dataset

from ._matrix import MatrixTable, looks_like_matrix, matrix_to_dataset, parse_matrix
from .constants import EXTENSIONS, MARKERS, METADATA_PREFIX, PRODUCER


def read_foss_winisi_text(path: Path | str) -> Dataset:
    """Read a FOSS text export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_foss_winisi_text(text, source_path=str(path))


def parse_foss_winisi_text(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a FOSS WinISI / ISIscan export."""
    table = parse_matrix(text, format_name="foss-winisi-text")
    dataset = matrix_to_dataset(
        table,
        format_name="foss-winisi-text",
        producer=PRODUCER,
        metadata_prefix=METADATA_PREFIX,
        source_path=source_path,
        notes=("FOSS WinISI / ISIscan text export",),
    )
    dataset.metadata["foss.variant"] = _variant(table)
    return dataset


def _variant(table: MatrixTable) -> str:
    if any(label.lower().startswith("p") for label in table.spectral_labels[:1]):
        return "wavelengths-block"
    return "numeric-header"


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a FOSS text export."""
    text = head.decode("utf-8", errors="replace")
    lowered = text.lower()
    if not any(marker in lowered for marker in MARKERS):
        return False
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    return looks_like_matrix(text)
