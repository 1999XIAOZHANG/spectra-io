"""Read the Horiba LabSpec text exports.

LabSpec writes a header of "#key=value" records followed by numeric rows. The
numeric part has three layouts:

* two column - one spectrum, the axis in the first column;
* series rows - the first row is the axis, every following row is one spectrum;
* map rows - the first row is the axis, every following row starts with the
  spatial x and y coordinates.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

#: Header key that carries the type of an axis.
KEY_AXIS_TYPE = "AxisType"

#: Header key that carries the unit of an axis.
KEY_AXIS_UNIT = "AxisUnit"

#: Unit strings mapped to the units we use.
UNIT_ALIASES = {
    "nm": "nm",
    "nanometer": "nm",
    "um": "um",
    "micron": "um",
    "cm-1": "cm-1",
    "1/cm": "cm-1",
    "ev": "eV",
}


def read_labspec(path: Path | str) -> Dataset:
    """Read a LabSpec text export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_labspec(text, source_path=str(path))


def parse_labspec(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a LabSpec export."""
    pairs: list[tuple[str, str]] = []
    axis_types: dict[int, str] = {}
    axis_units: dict[int, str] = {}
    rows: list[tuple[int, list[float]]] = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            body = stripped[1:]
            if "=" not in body:
                continue
            key, _, value = body.partition("=")
            key = key.strip()
            value = value.strip()
            index = _axis_index(key, KEY_AXIS_TYPE)
            if index is not None:
                axis_types[index] = value
            index = _axis_index(key, KEY_AXIS_UNIT)
            if index is not None:
                axis_units[index] = value
            pairs.append((key, value))
            continue
        numbers = _numbers(line)
        if numbers:
            tabs = len(line) - len(line.lstrip("\t"))
            rows.append((tabs, numbers))

    if not rows:
        raise FormatError(
            "the LabSpec export holds no numeric data",
            format_name="horiba-labspec",
        )

    layout = _layout(axis_types, rows)
    if layout == "two_column":
        x = np.asarray([numbers[0] for _, numbers in rows], dtype=np.float64)
        y = np.asarray([numbers[1] for _, numbers in rows], dtype=np.float64)
        unit = _unit(axis_units, 0)
    elif layout == "series_rows":
        x = np.asarray(rows[0][1], dtype=np.float64)
        spectra = []
        for _, numbers in rows[1:]:
            if len(numbers) != x.size + 1:
                raise FormatError(
                    "a LabSpec row does not match the axis length",
                    format_name="horiba-labspec",
                )
            spectra.append(numbers[1:])
        y = np.asarray(spectra, dtype=np.float64).T
        unit = _unit(axis_units, 1)
    else:
        x = np.asarray(rows[0][1], dtype=np.float64)
        spectra = []
        for _, numbers in rows[1:]:
            if len(numbers) != x.size + 2:
                raise FormatError(
                    "a LabSpec map row does not match the axis length",
                    format_name="horiba-labspec",
                )
            spectra.append(numbers[2:])
        y = np.asarray(spectra, dtype=np.float64).T
        unit = _unit(axis_units, 1)

    metadata = Metadata()
    for key, value in pairs:
        metadata["labspec.{}".format(key.lower().replace(" ", "_"))] = value
    metadata["labspec.layout"] = layout
    metadata["labspec.spectrum_count"] = 1 if y.ndim == 1 else int(y.shape[1])
    metadata["x.unit"] = unit

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="horiba-labspec",
        producer="Horiba LabSpec",
        source_path=source_path,
        notes=("LabSpec text export",),
    )

    return Dataset(
        x=Axis(x, unit=unit, label="axis"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _layout(axis_types: dict[int, str], rows: list[tuple[int, list[float]]]) -> str:
    """Which of the three numeric layouts the export uses."""
    x_type = axis_types.get(2, "").upper()
    y_type = axis_types.get(3, "").upper()
    if x_type == "X" and y_type == "Y":
        return "map_rows"
    first_tabs, first_numbers = rows[0]
    if len(rows) > 1 and len(rows[1][1]) == len(first_numbers) + 2:
        return "map_rows"
    if first_tabs >= 1 or (
        len(first_numbers) > 2 and len(rows) > 1 and len(rows[1][1]) == len(first_numbers) + 1
    ):
        return "series_rows"
    if all(len(numbers) == 2 for _, numbers in rows):
        return "two_column"
    raise FormatError(
        "the LabSpec export has an unsupported numeric layout",
        format_name="horiba-labspec",
    )


def _axis_index(key: str, prefix: str) -> int | None:
    """The index of an AxisType[N] or AxisUnit[N] header key."""
    if not key.startswith(prefix + "["):
        return None
    rest = key[len(prefix) + 1 :]
    if not rest.endswith("]"):
        return None
    try:
        return int(rest[:-1])
    except ValueError:
        return None


def _unit(axis_units: dict[int, str], index: int) -> str | None:
    """The unit of an axis, in our vocabulary."""
    for key in (index, 0, 1):
        value = axis_units.get(key)
        if value:
            return UNIT_ALIASES.get(value.strip().lower(), value.strip())
    return None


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
    """True when the head looks like a LabSpec text export."""
    text = head.decode("utf-8", errors="replace")
    lower = text.lower()
    labram = "#instrument=labram" in lower or "#instrument=\tlabram" in lower
    if "#acq. time" in lower and ("#axis" in lower or labram or "#laser" in lower):
        return True
    return labram and "#spectro" in lower and "#laser" in lower
