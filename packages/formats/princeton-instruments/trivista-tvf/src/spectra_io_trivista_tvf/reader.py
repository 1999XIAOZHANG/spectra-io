"""Read the XML based TriVista ``.tvf`` measurement file.

VistaControl stores one ``Document`` per measured spectrum. The document holds
an ASCII axis block (``xDim``), one or more ASCII frames (``Data``) and an XML
fragment (``InfoSerialized``) with the acquisition metadata. This reader keeps
to that documented layout and never guesses beyond it.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    AXIS_LABELS,
    AXIS_TOKEN,
    AXIS_UNITS,
    CALIBRATION_FIELDS,
    DETECTOR_FIELDS,
    EXTENSIONS,
    FRAME_SEPARATOR,
    INFO_CALIBRATION_GROUP,
    INFO_DETECTOR_GROUP,
    INFO_EXPERIMENT_GROUP,
    ROOT_TOKEN,
    VALUE_ARRAY_SEPARATOR,
)

#: The plugin name, also used in provenance and error messages.
FORMAT_NAME = "trivista-tvf"

#: Vendor software that writes the format.
PRODUCER = "Teledyne Princeton Instruments VistaControl"

#: Signal name for the measured spectrum.
SIGNAL_NAME = "intensity"


def read_trivista_tvf(path: Path | str) -> Dataset:
    """Read a ``.tvf`` file into a Dataset."""
    path = Path(path)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise FormatError(
            f"the .tvf file is not well-formed XML: {exc}",
            format_name=FORMAT_NAME,
        ) from exc
    return parse_trivista_tvf(root, source_path=str(path), title=path.stem)


def parse_trivista_tvf(
    root: ET.Element,
    *,
    source_path: str | None = None,
    title: str | None = None,
) -> Dataset:
    """Parse a parsed XML tree of a ``.tvf`` document."""
    document = _first(root, "Document")
    if document is None:
        raise FormatError(
            "the .tvf file has no <Document> element",
            format_name=FORMAT_NAME,
        )

    axis_element = _first(document, "xDim")
    if axis_element is None:
        raise FormatError(
            "the .tvf file has no <xDim> axis block",
            format_name=FORMAT_NAME,
        )
    axis_values, axis_unit, axis_label = _read_axis(axis_element)

    data_element = _first(document, "Data")
    if data_element is None:
        raise FormatError(
            "the .tvf file has no <Data> frame block",
            format_name=FORMAT_NAME,
        )
    frames, timestamps = _read_frames(data_element)

    matrix = np.asarray(frames, dtype=np.float64)
    if matrix.shape[1] != axis_values.size:
        raise FormatError(
            f"frames hold {matrix.shape[1]} values but the axis holds {axis_values.size} points",
            format_name=FORMAT_NAME,
        )

    values, axis_values, order = _ascending(matrix, axis_values)

    info = _read_info(document)
    metadata = _metadata(
        document=document,
        info=info,
        title=title,
        axis_unit=axis_unit,
        n_frames=values.shape[1],
        n_points=values.shape[0],
        timestamps=timestamps,
        order=order,
    )

    y = values[:, 0] if values.shape[1] == 1 else values
    z = None
    if values.shape[1] > 1:
        z = Axis(np.arange(values.shape[1], dtype=np.float64), label="frame")
    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=source_path,
        notes=("VistaControl XML .tvf export",),
    )
    return Dataset(
        x=Axis(axis_values, unit=axis_unit, label=axis_label),
        y=y,
        z=z,
        metadata=metadata,
        provenance=provenance,
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a VistaControl ``.tvf`` document."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    return ROOT_TOKEN in head and AXIS_TOKEN in head


def _read_axis(axis_element: ET.Element) -> tuple[np.ndarray, str | None, str | None]:
    """Read the sampled axis from the first ``ValueArray`` attribute."""
    carrier = None
    for element in axis_element.iter():
        if "ValueArray" in element.attrib:
            carrier = element
            break
    if carrier is None:
        raise FormatError(
            "the .tvf <xDim> block has no ValueArray attribute",
            format_name=FORMAT_NAME,
        )

    raw_unit = carrier.attrib.get("Unit")
    parts = carrier.attrib["ValueArray"].split(VALUE_ARRAY_SEPARATOR)
    try:
        declared = int(parts[0])
        values = np.asarray([float(part) for part in parts[1:]], dtype=np.float64)
    except ValueError as exc:
        raise FormatError(
            "the .tvf ValueArray attribute is not numeric",
            format_name=FORMAT_NAME,
        ) from exc

    if declared != values.size:
        raise FormatError(
            f"the .tvf ValueArray declares {declared} points but holds {values.size}",
            format_name=FORMAT_NAME,
        )
    unit = AXIS_UNITS.get(raw_unit or "", raw_unit)
    label = AXIS_LABELS.get(raw_unit or "", "x")
    return values, unit, label


def _read_frames(data_element: ET.Element) -> tuple[list[list[float]], list[str]]:
    """Read every frame body, split on the semicolon separator."""
    frames: list[list[float]] = []
    timestamps: list[str] = []
    for frame in list(data_element):
        text = (frame.text or "").strip()
        if not text:
            continue
        try:
            frames.append([float(value) for value in text.split(FRAME_SEPARATOR)])
        except ValueError as exc:
            raise FormatError(
                "a .tvf frame holds a non-numeric value",
                format_name=FORMAT_NAME,
            ) from exc
        timestamps.append(frame.attrib.get("TimeStamp", ""))

    if not frames:
        raise FormatError(
            "the .tvf <Data> block holds no frame",
            format_name=FORMAT_NAME,
        )
    widths = {len(frame) for frame in frames}
    if len(widths) != 1:
        raise FormatError(
            "the .tvf frames do not all have the same number of points",
            format_name=FORMAT_NAME,
        )
    return frames, timestamps


def _ascending(
    matrix: np.ndarray, axis_values: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """Transpose frames to (points, series) and order the axis ascending."""
    values = np.ascontiguousarray(matrix.T)
    order = None
    if values.shape[0] > 1 and not np.all(np.diff(axis_values) > 0):
        order = np.argsort(axis_values, kind="stable")
        axis_values = axis_values[order]
        values = values[order, :]
    return values, axis_values, order


def _read_info(document: ET.Element) -> dict[str, dict[str, str]]:
    """Parse the escaped ``InfoSerialized`` XML fragment into plain groups."""
    element = _first(document, "InfoSerialized")
    if element is None or not (element.text or "").strip():
        return {}
    try:
        info_root = ET.fromstring(element.text.strip())
    except ET.ParseError:
        return {}

    groups: dict[str, dict[str, str]] = {}
    for group in info_root.iter():
        if _local(group.tag) != "Group":
            continue
        name = group.attrib.get("Name")
        if not name:
            continue
        items = _group_items(group)
        if items:
            groups = _store_group(groups, name, items)
    return groups


def _group_items(group: ET.Element) -> dict[str, str]:
    """Flatten the ``Items`` children of one group; nested groups are skipped."""
    items: dict[str, str] = {}
    for container in group:
        if _local(container.tag) != "Items":
            continue
        for item in container:
            if _local(item.tag) != "Item":
                continue
            name = item.attrib.get("Name")
            if name:
                items[name] = item.attrib.get("Value", "")
    return items


def _store_group(
    groups: dict[str, dict[str, str]], name: str, items: dict[str, str]
) -> dict[str, dict[str, str]]:
    """Keep repeated group names distinct instead of overwriting them."""
    if name not in groups:
        groups[name] = items
        return groups
    index = 2
    while f"{name}{index}" in groups:
        index += 1
    groups[f"{name}{index}"] = items
    return groups


def _metadata(
    *,
    document: ET.Element,
    info: dict[str, dict[str, str]],
    title: str | None,
    axis_unit: str | None,
    n_frames: int,
    n_points: int,
    timestamps: list[str],
    order: np.ndarray | None,
) -> Metadata:
    """Build the metadata tree from the document attributes and info groups."""
    metadata = Metadata()
    metadata["x.unit"] = axis_unit
    metadata["y.label"] = SIGNAL_NAME
    metadata["tvf.n_points"] = n_points
    metadata["tvf.n_frames"] = n_frames
    if title:
        metadata["tvf.title"] = title

    for attribute in ("Label", "DataLabel", "RecordTime"):
        value = document.attrib.get(attribute)
        if value:
            metadata[f"tvf.{_snake(attribute)}"] = value

    detector = info.get(INFO_DETECTOR_GROUP, {})
    for source, target in DETECTOR_FIELDS.items():
        if source in detector:
            metadata[f"tvf.{target}"] = _number(detector[source])

    calibration = info.get(INFO_CALIBRATION_GROUP, {})
    for source, target in CALIBRATION_FIELDS.items():
        if source in calibration:
            metadata[f"tvf.{target}"] = _number(calibration[source])

    experiment = info.get(INFO_EXPERIMENT_GROUP, {})
    if "Overlap (%)" in experiment:
        metadata["tvf.glued"] = True
        metadata["tvf.overlap_percent"] = _number(experiment["Overlap (%)"])

    if info:
        metadata["tvf.info"] = info
    if order is not None:
        metadata["x.reordered"] = True
    if n_frames > 1 and all(timestamps):
        metadata["tvf.frame_timestamps"] = list(timestamps)
    return metadata


def _number(value: str) -> float | int | str:
    """Numbers as numbers, everything else untouched."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value
    return int(number) if number.is_integer() and "." not in value else number


def _first(root: ET.Element, tag: str) -> ET.Element | None:
    """First descendant with the given local name, document order."""
    for element in root.iter():
        if _local(element.tag) == tag:
            return element
    return None


def _local(tag: Any) -> str:
    """Local name of an ElementTree tag, without its namespace."""
    return str(tag).rsplit("}", 1)[-1]


def _snake(name: str) -> str:
    """CamelCase attribute names to snake_case metadata keys."""
    out: list[str] = []
    for index, char in enumerate(name):
        if char.isupper() and index:
            out.append("_")
        out.append(char.lower())
    return "".join(out)
