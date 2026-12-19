"""Read Consumer Physics SCiO CSV exports.

Two layouts exist: the app export with band-prefixed wavelength columns, and
the developer export with grouped spectrum and raw channels. Both are plain
CSV, so the plugin claims them by content rather than by file name.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: The axis unit of a SCiO spectrum.
X_UNIT = "nm"

#: How many band columns make an export recognisable.
MIN_BAND_COLUMNS = 32

#: The markers of the developer export.
DEVELOPER_MARKERS = ("num_wavelengths", "wavelengths_start")


def read_scio(path: Path | str) -> Dataset:
    """Read a SCiO CSV export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_scio(text, source_path=str(path))


def parse_scio(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a SCiO CSV export."""
    rows = [line for line in text.splitlines() if line.strip()]
    if not rows:
        raise FormatError("the SCiO export is empty", format_name="scio")

    header = _split(rows[0])
    bands = _band_columns(header)
    if len(bands) >= MIN_BAND_COLUMNS:
        return _read_bands(rows[1:], header, bands, source_path)
    if all(marker in text for marker in DEVELOPER_MARKERS):
        return _read_developer(rows[1:], header, source_path)
    raise FormatError("this CSV is not a SCiO export", format_name="scio")


def _read_bands(
    rows: list[str],
    header: list[str],
    bands: list[int],
    source_path: str | None,
) -> Dataset:
    """The app export: one row per spectrum, one column per band."""
    axis = []
    for index in bands:
        digits = "".join(char for char in header[index] if char.isdigit() or char == ".")
        try:
            axis.append(float(digits))
        except ValueError:
            axis.append(float(len(axis)))

    spectra = []
    for number, line in enumerate(rows, start=2):
        parts = _split(line)
        values = []
        for index in bands:
            if index >= len(parts):
                raise FormatError(
                    f"line {number} is shorter than the header",
                    format_name="scio",
                )
            values.append(_float(parts[index], line=number))
        spectra.append(values)

    if not spectra:
        raise FormatError("the SCiO export has no rows", format_name="scio")

    y = np.asarray(spectra, dtype=np.float64).T
    x = np.asarray(axis, dtype=np.float64)
    metadata = Metadata()
    metadata["scio.layout"] = "band"
    metadata["scio.band_count"] = len(bands)
    metadata["x.unit"] = X_UNIT

    provenance = Provenance(
        format_name="scio",
        producer="Consumer Physics",
        source_path=source_path,
        notes=("SCiO band export",),
    )
    return Dataset(
        x=Axis(x, unit=X_UNIT, label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _read_developer(rows: list[str], header: list[str], source_path: str | None) -> Dataset:
    """The developer export: grouped spectrum and raw channels per row."""
    groups = {"spectrum": [], "wr_raw": [], "sample_raw": []}
    for index, name in enumerate(header):
        for key in groups:
            if name.startswith(key):
                groups[key].append(index)

    series = {key: [] for key in groups}
    for number, line in enumerate(rows, start=2):
        parts = _split(line)
        for key, indices in groups.items():
            values = []
            for index in indices:
                if index >= len(parts):
                    raise FormatError(
                        f"line {number} is shorter than the header",
                        format_name="scio",
                    )
                values.append(_float(parts[index], line=number))
            series[key].append(values)

    columns = []
    names = []
    for key in ("spectrum", "wr_raw", "sample_raw"):
        if not series[key]:
            continue
        for position in range(len(series[key][0])):
            columns.append([row[position] for row in series[key]])
            names.append(f"{key}_{position}")

    if not columns:
        raise FormatError("the SCiO export has no channels", format_name="scio")

    y = np.column_stack([np.asarray(column, dtype=np.float64) for column in columns])
    x = np.arange(y.shape[0], dtype=np.float64)

    metadata = Metadata()
    metadata["scio.layout"] = "developer"
    metadata["scio.channels"] = names
    metadata["x.unit"] = X_UNIT

    provenance = Provenance(
        format_name="scio",
        producer="Consumer Physics",
        source_path=source_path,
        notes=("SCiO developer export",),
    )
    return Dataset(
        x=Axis(x, unit=X_UNIT, label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _band_columns(header: list[str]) -> list[int]:
    """The indices of the band-prefixed wavelength columns."""
    return [index for index, name in enumerate(header) if name.strip().lower().startswith("band")]


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a SCiO export."""
    text = head.decode("utf-8", errors="replace")
    rows = [line for line in text.splitlines() if line.strip()]
    if not rows:
        return False
    header = _split(rows[0])
    if len(_band_columns(header)) >= MIN_BAND_COLUMNS:
        return True
    return all(marker in text for marker in DEVELOPER_MARKERS)


def _split(line: str) -> list[str]:
    """Split a CSV line on commas."""
    return [part.strip() for part in line.split(",")]


def _float(text: str, *, line: int) -> float:
    """One numeric cell; a non-numeric value makes the file unreadable."""
    try:
        return float(text)
    except ValueError as exc:
        raise FormatError(
            f"line {line} of the SCiO export holds the non-numeric value {text!r}",
            format_name="scio",
        ) from exc
