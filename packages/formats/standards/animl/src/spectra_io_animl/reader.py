"""Read AnIML (Analytical Information Markup Language) XML documents.

AnIML stores measurements as a tree of series. A spectrum lives in a ``Series``
with an ``xAxisCategory`` and a ``yAxisCategory``; each ``IndividualResults``
carries a ``ResultSet`` with a ``Data`` element holding one numeric array per
axis, optionally followed by its ``Unit``. This reader walks that structure and
ignores everything else in the document.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    ATTR_SAMPLE_ID,
    ATTR_TECHNIQUE,
    ATTR_X_CATEGORY,
    ATTR_Y_CATEGORY,
    EXTENSIONS,
    NUMERIC_ARRAYS,
    PREFIXED_ROOT_TOKEN,
    ROOT_TOKEN,
    TAG_DATA,
    TAG_INDIVIDUAL_RESULTS,
    TAG_SAMPLE_ID,
    TAG_SERIES,
    UNIT_ATTRIBUTE,
    UNIT_TAGS,
)

#: The plugin name, also used in provenance and error messages.
FORMAT_NAME = "animl"

#: Default label when the document declares no axis category.
DEFAULT_DIMENSION_NAME = "x"


def read_animl(path: Path | str) -> Dataset:
    """Read an ``.animl`` file into a Dataset."""
    path = Path(path)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise FormatError(
            f"the .animl file is not well-formed XML: {exc}",
            format_name=FORMAT_NAME,
        ) from exc
    return parse_animl(root, source_path=str(path))


def parse_animl(root: ET.Element, *, source_path: str | None = None) -> Dataset:
    """Parse a parsed XML tree of an AnIML document."""
    if _local(root.tag) != "AnIML":
        raise FormatError(
            f"the root element is {_local(root.tag)!r}, not 'AnIML'",
            format_name=FORMAT_NAME,
        )

    records: list[dict[str, Any]] = []
    categories: tuple[str | None, str | None] = (None, None)
    _collect_series(root, categories, records)

    if not records:
        raise FormatError(
            "the AnIML document holds no numeric result series",
            format_name=FORMAT_NAME,
        )

    reordered = False
    for record in records:
        reordered = _ascending(record) or reordered

    metadata = Metadata()
    metadata["animl.n_spectra"] = len(records)
    metadata["x.unit"] = records[0]["x_unit"]
    metadata["y.unit"] = records[0]["y_unit"]
    metadata["y.label"] = records[0]["y_category"] or "signal"
    if records[0]["x_category"]:
        metadata["animl.x_axis_category"] = records[0]["x_category"]
    if records[0]["y_category"]:
        metadata["animl.y_axis_category"] = records[0]["y_category"]
    if reordered:
        metadata["x.reordered"] = True

    sample_id = _sample_id(root)
    if sample_id:
        metadata["sample.id"] = sample_id
    technique = _technique(root)
    if technique:
        metadata["animl.technique"] = technique

    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer="AnIML",
        source_path=source_path,
        notes=("AnIML XML document",),
    )

    if len(records) == 1:
        record = records[0]
        return Dataset(
            x=Axis(record["x"], unit=record["x_unit"], label=_label(record["x_category"])),
            y=record["y"],
            metadata=metadata,
            provenance=provenance,
        )

    if _shared_axis(records):
        matrix = np.column_stack([record["y"] for record in records])
        first = records[0]
        return Dataset(
            x=Axis(first["x"], unit=first["x_unit"], label=_label(first["x_category"])),
            y=matrix,
            z=Axis(np.arange(matrix.shape[1], dtype=np.float64), label="series"),
            metadata=metadata,
            provenance=provenance,
        )

    signals = tuple(
        Signal(
            values=record["y"],
            dims=("x",),
            coords={
                "x": Axis(
                    record["x"],
                    unit=record["x_unit"],
                    label=_label(record["x_category"]),
                )
            },
            name=f"spectrum {index + 1}",
        )
        for index, record in enumerate(records)
    )
    return Dataset.from_signals(signals, metadata=metadata, provenance=provenance)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an AnIML XML document."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    return ROOT_TOKEN in head or PREFIXED_ROOT_TOKEN in head


def _collect_series(
    element: ET.Element,
    categories: tuple[str | None, str | None],
    records: list[dict[str, Any]],
) -> None:
    """Walk the tree, remembering the axis categories of the enclosing series."""
    for child in element:
        name = _local(child.tag)
        if name == TAG_SERIES:
            child_categories = (
                child.attrib.get(ATTR_X_CATEGORY) or categories[0],
                child.attrib.get(ATTR_Y_CATEGORY) or categories[1],
            )
            _collect_series(child, child_categories, records)
        elif name == TAG_INDIVIDUAL_RESULTS:
            record = _record(child, categories)
            if record is not None:
                records.append(record)
        else:
            _collect_series(child, categories, records)


def _record(
    individual: ET.Element, categories: tuple[str | None, str | None]
) -> dict[str, Any] | None:
    """One result pair from an ``IndividualResults`` block."""
    data = _first(individual, TAG_DATA)
    if data is None:
        return None
    arrays, units = _arrays(data)
    if len(arrays) < 2:
        return None
    x, y = arrays[0], arrays[1]
    if x.size != y.size or x.size < 2:
        return None
    return {
        "x": x,
        "y": y,
        "x_unit": units[0] if units else None,
        "y_unit": units[1] if len(units) > 1 else None,
        "x_category": categories[0],
        "y_category": categories[1],
    }


def _arrays(data: ET.Element) -> tuple[list[np.ndarray], list[str | None]]:
    """Numeric arrays of a ``Data`` element, with the unit that follows each."""
    arrays: list[np.ndarray] = []
    units: list[str | None] = []
    pending: np.ndarray | None = None
    for child in data:
        name = _local(child.tag)
        if name in NUMERIC_ARRAYS:
            values = _floats(child.text)
            if values is None:
                pending = None
                continue
            arrays.append(values)
            units.append(None)
            pending = values
        elif name in UNIT_TAGS:
            if pending is not None:
                units[-1] = child.attrib.get(UNIT_ATTRIBUTE)
                pending = None
    return arrays, units


def _floats(text: str | None) -> np.ndarray | None:
    """Whitespace separated numbers of an array element."""
    if not text or not text.strip():
        return None
    try:
        values = np.asarray([float(token) for token in text.split()], dtype=np.float64)
    except ValueError:
        return None
    return values


def _ascending(record: dict[str, Any]) -> bool:
    """Order one record by ascending axis; True when the data was reversed."""
    x = record["x"]
    if x.size < 2 or np.all(np.diff(x) > 0):
        return False
    order = np.argsort(x, kind="stable")
    record["x"] = x[order]
    record["y"] = record["y"][order]
    return True


def _shared_axis(records: list[dict[str, Any]]) -> bool:
    """True when every result shares the same axis, so the stack is one signal."""
    first = records[0]["x"]
    return all(
        record["x"].size == first.size and np.array_equal(record["x"], first) for record in records
    )


def _sample_id(root: ET.Element) -> str | None:
    """The first sample identifier in the document."""
    for element in root.iter():
        if _local(element.tag) == TAG_SAMPLE_ID and (element.text or "").strip():
            return element.text.strip()
    for element in root.iter():
        if _local(element.tag) == "Sample" and element.attrib.get(ATTR_SAMPLE_ID):
            return element.attrib[ATTR_SAMPLE_ID]
    return None


def _technique(root: ET.Element) -> str | None:
    """The technique declared by the first series."""
    for element in root.iter():
        if _local(element.tag) == TAG_SERIES and element.attrib.get(ATTR_TECHNIQUE):
            return element.attrib[ATTR_TECHNIQUE]
    return None


def _label(category: str | None) -> str:
    """A readable axis label from the AnIML axis category."""
    return category.lower() if category else DEFAULT_DIMENSION_NAME


def _first(root: ET.Element, tag: str) -> ET.Element | None:
    for element in root.iter():
        if _local(element.tag) == tag:
            return element
    return None


def _local(tag: Any) -> str:
    """Local name of an ElementTree tag, without its namespace."""
    return str(tag).rsplit("}", 1)[-1]


__all__ = ["detect", "parse_animl", "read_animl"]
