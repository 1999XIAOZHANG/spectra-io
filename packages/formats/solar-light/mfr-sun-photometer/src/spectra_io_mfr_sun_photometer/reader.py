"""Read MFR-7 / MFRSR sun photometer text exports."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import CHANNEL_PREFIX, EXTENSIONS, MARKERS, METADATA_PREFIX, PRODUCER

#: A filter column name, for example ``Channel_415``.
CHANNEL_RE = re.compile(rf"{CHANNEL_PREFIX}[_ ]?(\d+)", re.IGNORECASE)

#: Fields that are metadata, not a filter channel.
ROW_FIELDS = ("record", "date", "time", "airmass", "air_mass", "mass")


def read_mfr_sun_photometer(path: Path | str) -> Dataset:
    """Read an MFR text export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_mfr_sun_photometer(text, source_path=str(path))


def parse_mfr_sun_photometer(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of an MFR-7 / MFRSR export."""
    lines = text.splitlines()
    metadata = Metadata()
    header_index = -1
    header_tokens: list[str] = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if CHANNEL_RE.search(stripped) and "record" in stripped.lower():
            header_index = index
            header_tokens = stripped.split()
            break
        _collect_header(stripped, metadata)
    if header_index < 0:
        raise FormatError("the MFR channel header is missing", format_name="mfr-sun-photometer")

    channels: list[tuple[int, int]] = []
    for position, token in enumerate(header_tokens):
        match = CHANNEL_RE.fullmatch(token.strip(","))
        if match:
            channels.append((position, int(match.group(1))))
    if not channels:
        raise FormatError(
            "the MFR header has no Channel_<nm> columns", format_name="mfr-sun-photometer"
        )
    wavelengths = np.asarray([wavelength for _, wavelength in channels], dtype=np.float64)
    if wavelengths.size > 1 and not np.all(np.diff(wavelengths) > 0):
        raise FormatError("MFR channels are not ascending", format_name="mfr-sun-photometer")

    record_index = _field_index(header_tokens, "record")
    time_index = _field_index(header_tokens, "time")
    airmass_index = _field_index(header_tokens, "airmass")

    rows: list[np.ndarray] = []
    records: list[str] = []
    times: list[str] = []
    air_masses: list[float] = []
    for number, line in enumerate(lines[header_index + 1 :], start=header_index + 2):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        cells = _row_cells(header_tokens, stripped)
        try:
            row = np.asarray(
                [_number(cells[position]) for position, _ in channels], dtype=np.float64
            )
        except (IndexError, ValueError) as exc:
            raise FormatError(
                f"line {number} has a malformed channel value",
                format_name="mfr-sun-photometer",
            ) from exc
        rows.append(row)
        records.append(
            cells[record_index] if record_index is not None and record_index < len(cells) else ""
        )
        times.append(
            cells[time_index] if time_index is not None and time_index < len(cells) else ""
        )
        try:
            air_masses.append(
                float(cells[airmass_index])
                if airmass_index is not None and airmass_index < len(cells)
                else float("nan")
            )
        except ValueError:
            air_masses.append(float("nan"))
    if not rows:
        raise FormatError("the MFR export has no observations", format_name="mfr-sun-photometer")

    y = np.vstack(rows).T
    if y.shape[1] == 1:
        y = y[:, 0]
    metadata[f"{METADATA_PREFIX}.channels_nm"] = [int(value) for value in wavelengths]
    metadata[f"{METADATA_PREFIX}.record_numbers"] = records
    metadata[f"{METADATA_PREFIX}.times"] = times
    metadata[f"{METADATA_PREFIX}.air_mass"] = air_masses
    metadata[f"{METADATA_PREFIX}.variant"] = "mfr-out-text"
    metadata["x.unit"] = "nm"
    provenance = Provenance(
        format_name="mfr-sun-photometer",
        producer=PRODUCER,
        source_path=source_path,
        notes=("MFR-7 / MFRSR fixed-channel text export",),
    )
    return Dataset(
        x=Axis(wavelengths, unit="nm", label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _collect_header(line: str, metadata: Metadata) -> None:
    if ":" in line:
        key, _, value = line.partition(":")
        key = key.strip().lower().replace(" ", "_")
        if key:
            metadata[f"{METADATA_PREFIX}.{key}"] = value.strip()


def _field_index(header: list[str], name: str) -> int | None:
    for index, token in enumerate(header):
        if token.strip(",").lower() == name:
            return index
    return None


def _row_cells(header: list[str], line: str) -> list[str]:
    cells = line.replace(",", " ").split()
    if len(cells) == len(header):
        return cells
    spans = [match.span() for match in re.finditer(r"\S+", line)]
    if len(spans) == len(header):
        return [line[start:stop] for start, stop in spans]
    return cells


def _number(text: str) -> float:
    value = float(text)
    if value in (-999.0, 9999.0):
        return float("nan")
    return value


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an MFR text export."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    lowered = text.lower()
    return any(marker in lowered for marker in MARKERS)
