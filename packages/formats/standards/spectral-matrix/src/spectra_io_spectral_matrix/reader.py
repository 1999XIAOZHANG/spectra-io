"""Read wide spectral matrices into the canonical Dataset."""

from __future__ import annotations

from pathlib import Path

from spectra_io import Dataset

from ._matrix import looks_like_matrix, matrix_to_dataset, parse_matrix
from .constants import METADATA_PREFIX, PRODUCER


def read_spectral_matrix(path: Path | str) -> Dataset:
    """Read a wide spectral matrix export."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_spectral_matrix(text, source_path=str(path))


def parse_spectral_matrix(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a wide spectral matrix export."""
    table = parse_matrix(text, format_name="spectral-matrix")
    return matrix_to_dataset(
        table,
        format_name="spectral-matrix",
        producer=PRODUCER,
        metadata_prefix=METADATA_PREFIX,
        source_path=source_path,
        notes=("wide spectral matrix export",),
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a wide spectral matrix."""
    return looks_like_matrix(head.decode("utf-8", errors="replace"))
