"""Read Microtops and AERONET MAN sun photometer text exports."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import CHANNEL_PREFIXES, EXTENSIONS, MARKERS, METADATA_PREFIX, PRODUCER

#: An AOT/AOD column with its filter wavelength.
CHANNEL_RE = re.compile(rf"^({'|'.join(CHANNEL_PREFIXES)})_(\d+)(?:nm)?$", re.IGNORECASE)

#: An AERONET uncertainty column.
STD_RE = re.compile(r"^STD_(\d+)(?:nm)?$", re.IGNORECASE)

#: Vendor missing value.
MISSING = -999.0


def read_microtops_sun_photometer(path: Path | str) -> Dataset:
    """Read a Microtops / MAN text export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_microtops_sun_photometer(text, source_path=str(path))


def parse_microtops_sun_photometer(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a Microtops or AERONET MAN export."""
    lines = text.splitlines()
    metadata = Metadata()
    header_index = -1
    header: list[str] = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        cells = _split(stripped)
        matches = [CHANNEL_RE.match(cell.strip()) for cell in cells]
        if sum(match is not None for match in matches) >= 3:
            header_index = index
            header = cells
            break
        _collect_preamble(stripped, metadata)
    if header_index < 0:
        raise FormatError(
            "the Microtops / MAN spectral header is missing",
            format_name="microtops-sun-photometer",
        )

    channels: list[tuple[int, int]] = []
    stds: list[tuple[int, int]] = []
    for position, cell in enumerate(header):
        name = cell.strip()
        match = CHANNEL_RE.match(name)
        if match:
            channels.append((position, int(match.group(2))))
            continue
        std_match = STD_RE.match(name)
        if std_match:
            stds.append((position, int(std_match.group(1))))
    if not channels:
        raise FormatError(
            "the export has no AOT_/AOD_ columns",
            format_name="microtops-sun-photometer",
        )
    wavelengths = np.asarray([wavelength for _, wavelength in channels], dtype=np.float64)
    order = np.argsort(wavelengths)
    wavelengths = wavelengths[order]
    channels = [channels[index] for index in order]
    stds.sort(key=lambda item: item[1])
    if wavelengths.size > 1 and not np.all(np.diff(wavelengths) > 0):
        raise FormatError(
            "the Microtops filters are not unique",
            format_name="microtops-sun-photometer",
        )

    delimiter = _delimiter(lines[header_index])
    rows: list[np.ndarray] = []
    std_rows: list[np.ndarray] = []
    row_meta: list[dict[str, str]] = []
    for number, line in enumerate(lines[header_index + 1 :], start=header_index + 2):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        cells = _split(stripped, delimiter)
        if len(cells) < len(header):
            cells = cells + [""] * (len(header) - len(cells))
        try:
            rows.append(
                np.asarray([_number(cells[position]) for position, _ in channels], dtype=np.float64)
            )
        except (IndexError, ValueError) as exc:
            raise FormatError(
                f"line {number} has a malformed AOT value",
                format_name="microtops-sun-photometer",
            ) from exc
        std_rows.append(
            np.asarray(
                [
                    _number(cells[position]) if position < len(cells) else float("nan")
                    for position, _ in stds
                ],
                dtype=np.float64,
            )
        )
        row_meta.append(
            {
                header[position].strip(): cells[position]
                for position in range(len(header))
                if position < len(cells)
                and not CHANNEL_RE.match(header[position].strip())
                and not STD_RE.match(header[position].strip())
                and cells[position]
            }
        )
    if not rows:
        raise FormatError(
            "the export has no observations",
            format_name="microtops-sun-photometer",
        )

    y = np.vstack(rows).T
    if y.shape[1] == 1:
        y = y[:, 0]
    metadata[f"{METADATA_PREFIX}.filters_nm"] = [int(value) for value in wavelengths]
    metadata[f"{METADATA_PREFIX}.rows"] = row_meta
    if stds:
        metadata[f"{METADATA_PREFIX}.std_filters_nm"] = [wavelength for _, wavelength in stds]
        metadata[f"{METADATA_PREFIX}.aot_std"] = np.vstack(std_rows).tolist()
    variant = (
        "aeronet-man-ascii" if "maritime aerosol network" in text.lower() else "microtops-text"
    )
    metadata[f"{METADATA_PREFIX}.variant"] = variant
    metadata["x.unit"] = "nm"
    notes = ["sun photometer aerosol optical thickness"]
    if variant == "aeronet-man-ascii":
        notes.append("AERONET MAN ASCII is a scoped profile")
    provenance = Provenance(
        format_name="microtops-sun-photometer",
        producer=PRODUCER,
        source_path=source_path,
        notes=tuple(notes),
    )
    return Dataset(
        x=Axis(wavelengths, unit="nm", label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _collect_preamble(line: str, metadata: Metadata) -> None:
    if ":" in line:
        key, _, value = line.partition(":")
    elif "=" in line:
        key, _, value = line.partition("=")
    else:
        return
    key = key.strip().lower().replace(" ", "_")
    if key:
        metadata[f"{METADATA_PREFIX}.{key}"] = value.strip()


def _delimiter(header_line: str) -> str | None:
    counts = {
        ",": header_line.count(","),
        "\t": header_line.count("\t"),
        ";": header_line.count(";"),
    }
    delimiter, count = max(counts.items(), key=lambda item: item[1])
    return delimiter if count else None


def _split(line: str, delimiter: str | None = None) -> list[str]:
    if delimiter is not None and delimiter in line:
        return [cell.strip().strip('"') for cell in line.split(delimiter)]
    if "," in line:
        return [cell.strip().strip('"') for cell in line.split(",")]
    if "\t" in line:
        return [cell.strip().strip('"') for cell in line.split("\t")]
    return line.split()


def _number(text: str) -> float:
    value = float(text)
    if value == MISSING:
        return float("nan")
    return value


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a Microtops / MAN text export."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    lowered = text.lower()
    if any(marker in lowered for marker in MARKERS):
        return True
    for line in text.splitlines()[:40]:
        cells = _split(line.strip())
        if sum(CHANNEL_RE.match(cell.strip()) is not None for cell in cells) >= 3:
            return True
    return False
