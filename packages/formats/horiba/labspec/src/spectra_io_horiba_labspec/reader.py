"""Read the Horiba LabSpec exports.

Three containers are routed by content and suffix:

* a ``#key=value`` text export (``.txt``, ``.dat``) whose numeric part has three
  layouts - two column, series rows and map rows;
* a LabSpec 6 binary single-spectrum file (``.l6s``), handled in ``_l6s``;
* a LabSpec XML export (``.xml``), handled in ``_xml``.

Maps (``.l6m``) belong to the separate ``horiba-l6m`` plugin and are never
claimed here, even though the binary container signature is shared.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from ._l6s import parse_l6s
from ._xml import looks_like_xml, parse_labspec_xml
from .constants import (
    EXTENSIONS,
    KEY_AXIS_TYPE,
    KEY_AXIS_UNIT,
    MAGIC,
    UNIT_ALIASES,
)


def read_labspec(path: Path | str) -> Dataset:
    """Read a LabSpec export into a Dataset."""
    path = Path(path)
    data = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".l6m":
        raise FormatError(
            "a LabSpec 6 .l6m map belongs to the horiba-l6m plugin",
            format_name="horiba-labspec",
        )
    if suffix == ".l6s" or data.startswith(MAGIC):
        return parse_l6s(data, source_path=str(path))
    text = data.decode("utf-8", errors="replace")
    if looks_like_xml(data) or suffix == ".xml":
        return parse_labspec_xml(text, source_path=str(path))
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
    """True when the head looks like one of the LabSpec exports.

    ``.l6m`` is excluded explicitly: the map plugin owns it. A ``.l6s`` file is
    recognised by the shared ``LabSpec6`` signature, and an XML export by the
    ``LSX_`` element prefix, so the `.xml` suffix is not claimed on its own.
    """
    lowered = suffix.lower()
    if lowered == ".l6m":
        return False
    if lowered == ".l6s":
        return head.startswith(MAGIC)
    if head.startswith(MAGIC):
        # A .l6m map shares the signature but belongs to horiba-l6m, so the
        # signature alone never claims a file.
        return False
    if looks_like_xml(head):
        return lowered in ("", ".xml")
    if lowered in (".xml", ".l6s"):
        return False
    return _looks_like_text(head)


def _looks_like_text(head: bytes) -> bool:
    """True when the head carries the LabSpec text header clues."""
    text = head.decode("utf-8", errors="replace")
    lower = text.lower()
    labram = "#instrument=labram" in lower or "#instrument=\tlabram" in lower
    if "#acq. time" in lower and ("#axis" in lower or labram or "#laser" in lower):
        return True
    return labram and "#spectro" in lower and "#laser" in lower


def read_l6s(path: Path | str) -> Dataset:
    """Read a LabSpec 6 single-spectrum file into a Dataset."""
    return parse_l6s(Path(path).read_bytes(), source_path=str(path))


__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_labspec",
    "parse_labspec_xml",
    "parse_l6s",
    "read_labspec",
    "read_l6s",
]
