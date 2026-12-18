"""Read NumPy .npy files into the canonical Dataset."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import MAGIC


def read_npy(path: Path | str) -> Dataset:
    """Read a .npy file into a Dataset."""
    path = Path(path)
    return parse_npy(path.read_bytes(), source_path=str(path))


def parse_npy(raw: bytes, *, source_path: str | None = None) -> Dataset:
    """Parse the bytes of a .npy file.

    A one dimensional array becomes one spectrum whose X axis is the point
    index; a two dimensional array becomes one series per row.
    """
    if raw[: len(MAGIC)] != MAGIC:
        raise FormatError("not a .npy file", format_name="npy")

    major, minor = raw[6], raw[7]
    if major == 1:
        header_length = int.from_bytes(raw[8:10], "little")
        offset = 10
    elif major in (2, 3):
        header_length = int.from_bytes(raw[8:12], "little")
        offset = 12
    else:
        raise FormatError(
            f"unsupported .npy version {major}.{minor}",
            format_name="npy",
        )

    header_text = raw[offset : offset + header_length].decode("latin-1").strip()
    try:
        header = ast.literal_eval(header_text)
    except (SyntaxError, ValueError) as exc:
        raise FormatError(
            "the .npy header is not a valid literal",
            offset=offset,
            format_name="npy",
        ) from exc

    descr = header.get("descr", "<f8")
    shape = tuple(header.get("shape", ()))
    fortran = bool(header.get("fortran_order", False))

    payload = raw[offset + header_length :]
    if not header_text.endswith("\n"):
        # A writer that left the padding out of the length field; skip it.
        payload = payload.lstrip(b" \r\n")
    dtype = np.dtype(descr)
    count = int(np.prod(shape)) if shape else 1
    if count * dtype.itemsize > len(payload):
        raise FormatError(
            "the .npy payload is shorter than its header claims",
            offset=offset + header_length,
            format_name="npy",
        )
    array = np.frombuffer(payload, dtype=dtype, count=count)
    if shape:
        array = array.reshape(shape, order="F" if fortran else "C")

    if array.ndim == 1:
        y = array.astype(np.float64)
        x = np.arange(y.size, dtype=np.float64)
    elif array.ndim == 2:
        y = array.astype(np.float64).T
        x = np.arange(y.shape[0], dtype=np.float64)
    else:
        raise FormatError(
            f"only one and two dimensional arrays are supported, got {array.ndim} dimensions",
            format_name="npy",
        )

    metadata = Metadata()
    metadata["npy.descr"] = descr
    metadata["npy.shape"] = shape
    metadata["npy.fortran_order"] = fortran

    provenance = Provenance(
        format_name="npy",
        producer="numpy",
        source_path=source_path,
        notes=("NumPy .npy container",),
    )

    return Dataset(
        x=Axis(x, unit=None, label="index"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )
