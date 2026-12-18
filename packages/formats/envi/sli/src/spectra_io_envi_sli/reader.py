"""Read ENVI spectral libraries: a .sli payload described by a .hdr header.

The header is plain text. For a spectral library the payload holds one spectrum
per row and the wavelength axis is listed in the header.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: The first token of an ENVI header.
HEADER_MAGIC = "ENVI"

#: ENVI data type -> numpy dtype.
DATA_TYPES = {
    1: "u1",
    2: "<i2",
    3: "<i4",
    4: "<f4",
    5: "<f8",
    12: "<u2",
    13: "<u4",
    14: "<i8",
    15: "<u8",
}

#: The integer and float patterns of a header value.
INTEGER_RE = re.compile(r"[-+]?\d+")
FLOAT_RE = re.compile(r"[-+]?\d*\.\d+([eE][-+]?\d+)?")


def read_sli(path: Path | str) -> Dataset:
    """Read an ENVI spectral library into a Dataset."""
    path = Path(path)
    header_path = path.with_suffix(".hdr")
    if not header_path.exists():
        raise FormatError(
            f"the ENVI header {header_path.name} is missing",
            format_name="envi-sli",
        )
    header = parse_header(header_path.read_text(encoding="utf-8", errors="replace"))
    payload_path = _payload_path(path, header)
    values = _read_payload(payload_path, header)

    samples = int(header.get("samples", 0) or 0)
    lines = int(header.get("lines", 0) or 0)
    if samples <= 0 or lines <= 0:
        raise FormatError(
            "the ENVI header does not declare samples and lines",
            format_name="envi-sli",
        )
    if values.size < samples * lines:
        raise FormatError(
            "the ENVI payload is shorter than the header declares",
            format_name="envi-sli",
        )

    table = values[: samples * lines].reshape(lines, samples)
    wavelengths = header.get("wavelength") or []
    if len(wavelengths) == samples:
        x = np.asarray(wavelengths, dtype=np.float64)
    else:
        x = np.arange(samples, dtype=np.float64)

    y = table.T

    metadata = Metadata()
    for key, value in header.items():
        if isinstance(value, list):
            metadata[f"envi.{key}"] = len(value)
        else:
            metadata[f"envi.{key}"] = value
    names = header.get("spectra names") or []
    if names:
        metadata["envi.spectra_names"] = names
    unit = header.get("wavelength units") or None
    metadata["x.unit"] = unit

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="envi-sli",
        producer="ENVI",
        source_path=str(path),
        notes=("ENVI spectral library",),
    )

    return Dataset(
        x=Axis(x, unit=unit, label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def parse_header(text: str) -> dict:
    """Parse an ENVI header into its key/value pairs."""
    lines = text.splitlines()
    if not lines or lines[0].strip().upper() != HEADER_MAGIC:
        raise FormatError("the file does not start with ENVI", format_name="envi-sli")

    header: dict = {}
    index = 1
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if value.startswith("{") and not value.endswith("}"):
            parts = [value]
            while index < len(lines) and not parts[-1].endswith("}"):
                parts.append(lines[index].strip())
                index += 1
            value = " ".join(parts)
        if value.startswith("{") and value.endswith("}"):
            inner = value[1:-1].strip()
            header[key] = [part.strip() for part in inner.split(",") if part.strip()]
        elif INTEGER_RE.fullmatch(value):
            header[key] = int(value)
        elif FLOAT_RE.fullmatch(value):
            header[key] = float(value)
        else:
            header[key] = value
    return header


def _payload_path(path: Path, header: dict) -> Path:
    """Where the binary payload lives."""
    declared = header.get("data file")
    if isinstance(declared, str) and declared.strip():
        candidate = path.parent / declared.strip()
        if candidate.exists():
            return candidate
    return path


def _read_payload(path: Path, header: dict) -> np.ndarray:
    """Read the binary payload with the declared type and byte order."""
    data_type = int(header.get("data type", 4) or 4)
    dtype = DATA_TYPES.get(data_type)
    if dtype is None:
        raise FormatError(
            f"unknown ENVI data type {data_type}",
            format_name="envi-sli",
        )
    byte_order = int(header.get("byte order", 0) or 0)
    if byte_order == 1 and dtype.startswith("<"):
        dtype = ">" + dtype[1:]
    offset = int(header.get("header offset", 0) or 0)
    raw = path.read_bytes()[offset:]
    count = len(raw) // np.dtype(dtype).itemsize
    return np.frombuffer(raw, dtype=dtype, count=count).astype(np.float64)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an ENVI header."""
    text = head.decode("utf-8", errors="replace")
    first = text.splitlines()[0].strip().upper() if text.splitlines() else ""
    return first == HEADER_MAGIC
