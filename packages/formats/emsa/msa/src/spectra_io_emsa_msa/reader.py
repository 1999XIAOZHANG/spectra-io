"""Read EMSA/MAS MSA files (ISO 22029).

Plain ASCII: a header of "#KEY: value" records, then the data section between
#SPECTRUM and #ENDOFDATA. The data is either explicit X/Y pairs or an
ordinate only array.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: The header record that starts the data section.
KEY_SPECTRUM = "SPECTRUM"

#: The header record that ends the data section.
KEY_END_OF_DATA = "ENDOFDATA"

#: The header record that says whether the data carries an X column.
KEY_DATATYPE = "DATATYPE"


def read_msa(path: Path | str) -> Dataset:
    """Read a .msa file into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_msa(text, source_path=str(path))


def parse_msa(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a .msa file."""
    metadata = Metadata()
    headers: dict[str, str] = {}
    repeated: dict[str, list[str]] = {}

    axis_values: list[float] = []
    values: list[float] = []
    in_data = False

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            body = line.lstrip("#").strip()
            key, _, value = body.partition(":")
            key = key.strip().upper()
            value = value.strip()
            if key == KEY_SPECTRUM:
                in_data = True
                continue
            if key == KEY_END_OF_DATA:
                in_data = False
                continue
            if key:
                headers[key] = value
                repeated.setdefault(key, []).append(value)
            continue
        if not in_data:
            continue
        numbers = _numbers(line)
        if not numbers:
            continue
        if len(numbers) >= 2:
            axis_values.append(numbers[0])
            values.append(numbers[1])
        else:
            axis_values.append(float(len(axis_values)))
            values.append(numbers[0])

    if not values:
        raise FormatError("the .msa file holds no data", format_name="emsa-msa")

    data_type = headers.get(KEY_DATATYPE, "").upper()
    if data_type == "Y":
        axis_values = [float(index) for index in range(len(values))]

    x = np.asarray(axis_values, dtype=np.float64)
    y = np.asarray(values, dtype=np.float64)

    for key, value in headers.items():
        metadata[f"msa.{key.lower()}"] = value
    for key, items in repeated.items():
        if len(items) > 1:
            metadata[f"msa.{key.lower()}.all"] = items

    axis_unit = headers.get("XUNITS", "").strip()
    metadata["x.unit"] = axis_unit or None
    signal_name = headers.get("YLABEL", "").strip() or "signal"
    metadata["msa.signal"] = signal_name
    metadata["msa.datatype"] = data_type or "XY"

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="emsa-msa",
        producer="EMSA/MAS",
        source_path=source_path,
        notes=("ISO 22029 ASCII interchange",),
    )

    return Dataset(
        x=Axis(x, unit=axis_unit or None, label="x"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _numbers(line: str) -> list[float]:
    """The numbers of a data line, whatever the separator is."""
    normalised = line.replace(",", " ").replace(";", " ").replace("\t", " ")
    values = []
    for token in normalised.split():
        try:
            values.append(float(token))
        except ValueError:
            return values
    return values


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an EMSA/MAS file."""
    if suffix and suffix.lower() != ".msa":
        return False
    text = head.decode("utf-8", errors="replace").upper()
    return "#FORMAT" in text
