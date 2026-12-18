"""Read BUCHI NIRCal .nir files."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    BEGIN_MARKER,
    END_MARKER,
    SPECTRUM_INFO_MARKER,
    VALUES_RE,
    WAVENUMBER_RE,
)


def read_nircal(path: Path | str) -> Dataset:
    """Read the spectra and wavenumber axis from a NIRCal project file."""
    path = Path(path)
    buffer = path.read_bytes()
    head = buffer[:4096].decode("latin-1", errors="ignore")
    if "NIRCAL Project File" not in head:
        raise FormatError("the file is not a BUCHI NIRCal project", format_name="buchi-nircal")

    segments = [
        match.group(1)
        for match in re.finditer(
            re.escape(BEGIN_MARKER) + b"(.*?)" + re.escape(END_MARKER),
            buffer,
            re.DOTALL,
        )
    ]
    if not segments:
        raise FormatError(
            "NIRCal file has no begin/end spectrum blocks", format_name="buchi-nircal"
        )

    lengths = Counter(len(segment) // 8 for segment in segments if len(segment) % 8 == 0)
    if not lengths:
        raise FormatError(
            "NIRCal spectrum blocks are not float64 arrays", format_name="buchi-nircal"
        )

    marker_count = len(re.findall(re.escape(SPECTRUM_INFO_MARKER), buffer))
    n_spectra = max(1, marker_count - 1) if marker_count else len(segments)

    n_points = lengths.most_common(1)[0][0]
    usable = [segment for segment in segments if len(segment) == n_points * 8]
    if len(usable) < n_spectra:
        n_spectra = len(usable)
    if not usable:
        raise FormatError("NIRCal file has no usable spectra", format_name="buchi-nircal")

    spectra = [
        np.frombuffer(segment, dtype="<f8", count=n_points).astype(np.float64)
        for segment in usable[:n_spectra]
    ]
    y = np.column_stack(spectra) if len(spectra) > 1 else spectra[0]

    x, source = _read_wavenumbers(buffer, n_points)
    if x is None:
        x = np.arange(n_points, dtype=np.float64)
        source = "index"
    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()

    metadata = Metadata()
    metadata["nircal.n_spectra"] = len(spectra)
    metadata["nircal.n_points"] = n_points
    metadata["nircal.wavenumber_source"] = source
    provenance = Provenance(
        format_name="buchi-nircal",
        producer="BUCHI NIRCal",
        source_path=str(path),
        notes=("NIRCal project spectra",),
    )
    return Dataset(
        x=Axis(x, unit="cm-1" if source != "index" else None, label="wavenumber"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _read_wavenumbers(buffer: bytes, n_points: int) -> tuple[np.ndarray | None, str]:
    matches = list(re.finditer(VALUES_RE, buffer))
    for match in matches:
        if int(match.group(1)) != n_points:
            continue
        end = len(buffer)
        for following in matches:
            if following.start() > match.end():
                end = following.start()
                break
        block = buffer[match.end() : end]
        values = [float(value.decode("ascii")) for value in re.findall(WAVENUMBER_RE, block)]
        if len(values) >= n_points:
            return np.asarray(values[-n_points:], dtype=np.float64), "text"
    return None, "index"
