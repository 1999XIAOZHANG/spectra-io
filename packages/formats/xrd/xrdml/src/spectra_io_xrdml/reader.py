"""Read PANalytical XRDML documents into the canonical Dataset.

One ``scan`` element becomes one Signal. Scans of different widths therefore
stay separate instead of being forced onto a shared axis, and a document with
five scans returns five signals.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    COUNTS_UNIT,
    DATA_POINTS_ELEMENT,
    DEFAULT_AXIS,
    DEFAULT_UNIT,
    END_POSITION_ELEMENT,
    EXTENSIONS,
    INTENSITIES_ELEMENT,
    POSITIONS_ELEMENT,
    ROOT_ELEMENT,
    SCAN_ELEMENT,
    SINGLE_POSITION_ELEMENT,
    START_POSITION_ELEMENT,
)


def read_xrdml(path: Path | str) -> Dataset:
    """Read one XRDML document into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse_xrdml(text, source_path=str(path))


def parse_xrdml(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a XRDML document."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise _reject(f"the document is not well-formed XML ({exc})") from exc

    if _local(root.tag) != ROOT_ELEMENT:
        raise _reject(f"the root element is {_local(root.tag)!r}, not {ROOT_ELEMENT!r}")

    namespace = _namespace(root.tag)
    scans = [element for element in root.iter() if _local(element.tag) == SCAN_ELEMENT]
    if not scans:
        raise _reject("the document holds no <scan> element")

    signals = [_signal(scan, index, len(scans)) for index, scan in enumerate(scans)]
    metadata = _metadata(root, namespace, scans, signals)
    provenance = Provenance(
        format_name="xrdml",
        producer="PANalytical (Malvern Panalytical)",
        source_path=source_path,
        spec_revision=namespace or None,
        notes=("PANalytical XRDML document",),
    )
    return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a XRDML document."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace").lower()
    return ROOT_ELEMENT.lower() in text and "xrdml" in text


def _reject(reason: str) -> FormatError:
    return FormatError(
        f"{reason}; the xrdml reader expects a PANalytical XRDML document with an "
        "<xrdMeasurements> root and at least one <scan>. Export the pattern from "
        "HighScore as .xy or .csv, or convert it to XRDML.",
        format_name="xrdml",
    )


def _local(tag: str) -> str:
    """The element name without its namespace."""
    return tag.rpartition("}")[2] if "}" in tag else tag


def _namespace(tag: str) -> str:
    """The namespace URI of a tag, or an empty string."""
    if tag.startswith("{"):
        return tag[1:].partition("}")[0]
    return ""


def _find(element: ET.Element, name: str) -> ET.Element | None:
    for child in element.iter():
        if _local(child.tag) == name:
            return child
    return None


def _text(element: ET.Element | None) -> str:
    return "" if element is None or element.text is None else element.text.strip()


def _values(element: ET.Element | None) -> np.ndarray:
    if element is None:
        return np.empty(0, dtype=np.float64)
    return np.asarray([float(token) for token in _text(element).split()], dtype=np.float64)


def _signal(scan: ET.Element, index: int, total: int) -> Signal:
    data_points = _find(scan, DATA_POINTS_ELEMENT)
    if data_points is None:
        raise _reject(f"scan {index + 1} holds no <{DATA_POINTS_ELEMENT}> block")

    intensities = _values(_find(data_points, INTENSITIES_ELEMENT))
    if intensities.size == 0:
        raise _reject(f"scan {index + 1} holds no intensities")

    positions = _find(data_points, POSITIONS_ELEMENT)
    axis, label, unit = _axis(positions, scan, intensities.size)

    if axis.size != intensities.size:
        raise _reject(
            f"scan {index + 1} has {axis.size} positions but {intensities.size} intensities"
        )

    if not np.all(np.diff(axis) > 0):
        if np.all(np.diff(axis) < 0):
            axis = axis[::-1].copy()
            intensities = intensities[::-1].copy()
        elif axis.size > 1:
            raise _reject(f"scan {index + 1} has a non-monotonic {label} axis")

    name = f"scan {index + 1}" if total > 1 else None
    return Signal(
        values=intensities,
        dims=("x",),
        coords={"x": Axis(axis, unit=unit, label=label)},
        role="sample",
        name=name,
    )


def _axis(
    positions: ET.Element | None, scan: ET.Element, n_points: int
) -> tuple[np.ndarray, str, str]:
    """Return the sampled axis, its label and its unit."""
    label = DEFAULT_AXIS
    unit = DEFAULT_UNIT
    if positions is not None:
        label = positions.get("axis") or scan.get("scanAxis") or DEFAULT_AXIS
        unit = positions.get("unit") or DEFAULT_UNIT

    start = _find(positions, START_POSITION_ELEMENT) if positions is not None else None
    end = _find(positions, END_POSITION_ELEMENT) if positions is not None else None
    if start is not None and end is not None:
        first = float(_text(start))
        last = float(_text(end))
        return np.linspace(first, last, n_points), label, unit

    if positions is not None:
        listed = [
            float(_text(child))
            for child in positions
            if _local(child.tag) == SINGLE_POSITION_ELEMENT and _text(child)
        ]
        if listed:
            return np.asarray(listed, dtype=np.float64), label, unit

    header = _find(scan, "header")
    header_start = _find(header, START_POSITION_ELEMENT) if header is not None else None
    header_end = _find(header, END_POSITION_ELEMENT) if header is not None else None
    if header_start is not None and header_end is not None:
        first = _first_number(header_start)
        last = _first_number(header_end)
        if first is not None and last is not None:
            return np.linspace(first, last, n_points), label, unit

    raise _reject("the scan declares neither a position range nor a position list")


def _first_number(element: ET.Element) -> float | None:
    """The first number inside a header element, however it is nested."""
    for node in element.iter():
        for token in _text(node).split():
            try:
                return float(token)
            except ValueError:
                continue
    return None


def _metadata(
    root: ET.Element,
    namespace: str,
    scans: list[ET.Element],
    signals: list[Signal],
) -> Metadata:
    metadata = Metadata()
    metadata["x.label"] = signals[0].x.label
    metadata["x.unit"] = signals[0].x.unit
    metadata["y.unit"] = COUNTS_UNIT
    metadata["xrdml.namespace"] = namespace
    metadata["xrdml.scans"] = len(scans)

    sample = _find(root, "id")
    if sample is not None and _text(sample):
        metadata["sample.id"] = _text(sample)

    wavelength = _find(root, "usedWavelength")
    if wavelength is not None:
        values = {_local(child.tag): _text(child) for child in wavelength if _text(child)}
        if values:
            metadata["xrdml.wavelengths_angstrom"] = values

    records = []
    for index, scan in enumerate(scans):
        record: dict[str, object] = {
            "index": index,
            "mode": scan.get("mode"),
            "append_number": scan.get("appendNumber"),
            "scan_axis": scan.get("scanAxis"),
            "axis_label": signals[index].x.label,
            "axis_unit": signals[index].x.unit,
        }
        count_time = _find(scan, "scanTimePerStep")
        if count_time is not None and _text(count_time):
            record["scan_time_per_step"] = _text(count_time)
            record["scan_time_per_step_unit"] = count_time.get("unit")
        header = _find(scan, "header")
        step = _find(header, "stepSize") if header is not None else None
        if step is not None:
            record["step_size"] = _first_number(step)
        records.append(record)
    metadata["xrdml.scan_records"] = records

    reordered = [index for index, scan in enumerate(scans) if _scan_is_descending(scan)]
    if reordered:
        metadata["x.reordered"] = True
        metadata["xrdml.reordered_scans"] = reordered
    return metadata


def _scan_is_descending(scan: ET.Element) -> bool:
    """True when the scan's positions run from high to low."""
    data_points = _find(scan, DATA_POINTS_ELEMENT)
    if data_points is None:
        return False
    positions = _find(data_points, POSITIONS_ELEMENT)
    if positions is None:
        return False
    start = _find(positions, START_POSITION_ELEMENT)
    end = _find(positions, END_POSITION_ELEMENT)
    if start is None or end is None or not _text(start) or not _text(end):
        return False
    return float(_text(start)) > float(_text(end))
