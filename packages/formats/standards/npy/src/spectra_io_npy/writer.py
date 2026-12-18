"""Write the canonical Dataset as a NumPy .npy file."""

from __future__ import annotations

from pathlib import Path

from spectra_io import Dataset

from .constants import ALIGNMENT, MAGIC, WRITE_VERSION


def write_npy(path: Path | str, dataset: Dataset) -> None:
    """Write a dataset as a .npy file."""
    Path(path).write_bytes(render_npy(dataset))


def render_npy(dataset: Dataset) -> bytes:
    """Build the bytes of a .npy file."""
    values = dataset.to_2d().T
    header = '{"descr": "<f8", "fortran_order": False, "shape": ' + str(values.shape) + ", }"
    # The length field covers the header, the padding and the trailing newline,
    # and the data starts on a 64 byte boundary.
    prefix_length = len(MAGIC) + 2 + 2
    padding = ALIGNMENT - ((prefix_length + len(header) + 1) % ALIGNMENT)
    if padding == ALIGNMENT:
        padding = 0
    total = len(header) + padding + 1
    prefix = (
        MAGIC
        + bytes(WRITE_VERSION)
        + total.to_bytes(2, "little")
        + header.encode("latin-1")
        + b" " * padding
        + b"\n"
    )
    return prefix + values.astype("<f8").tobytes()
