"""Read Horiba LabSpec XML exports.

The document is a tree of ``LSX`` elements whose tag carries no meaning: the
``ID`` attribute does. A ``LSX_Tree`` holds the metadata and the axis, a
``LSX_Matrix`` holds one ``LSX_Row`` per spectrum, and every row is a
space-separated list of intensities on the axis declared in the tree.

Only the structural facts needed to rebuild the dataset are interpreted:
identifier values, the axis array, the row arrays and the optional navigation
axes. Everything else in the metadata tree is preserved as string key/value
pairs instead of being typed.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

import numpy as np
from spectra_io import Dataset, FormatError, Metadata, Provenance

from .constants import (
    UNIT_ALIASES,
    XML_ABSOLUTE_WAVENUMBER_SUFFIX,
    XML_ATTR_ID,
    XML_ID_AXIS_ARRAY,
    XML_ID_AXIS_CONTAINER,
    XML_ID_AXIS_ROOT,
    XML_ID_DATE,
    XML_ID_FILE_INFO,
    XML_ID_KEY,
    XML_ID_MEASUREMENT_TYPE,
    XML_ID_METADATA_ROOT,
    XML_ID_NAME,
    XML_ID_NAV1,
    XML_ID_NAV2,
    XML_ID_SETUP,
    XML_ID_SIGNAL_AXIS,
    XML_ID_SIGNAL_TYPE,
    XML_ID_TITLE,
    XML_ID_UNITS,
    XML_ID_VALUE1,
    XML_ID_VALUE2,
    XML_SECOND_VALUE_KEYS,
    XML_TAG_MATRIX,
    XML_TAG_PREFIX,
    XML_TAG_ROW,
    XML_TAG_TREE,
)


def looks_like_xml(head: bytes) -> bool:
    """True when the head looks like a LabSpec XML export."""
    text = head.decode("utf-8", errors="replace").lstrip()
    if not text.startswith("<"):
        return False
    return XML_TAG_PREFIX + "_" in text


def parse_labspec_xml(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a LabSpec XML export."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise FormatError(
            f"the LabSpec XML export is not well-formed ({exc})",
            format_name="horiba-labspec",
        ) from exc

    tree = _first(root, XML_TAG_TREE)
    matrix = _first(root, XML_TAG_MATRIX)
    if matrix is None:
        raise FormatError(
            "the LabSpec XML export holds no LSX_Matrix element",
            format_name="horiba-labspec",
        )
    rows = [child for child in matrix if _local(child.tag) == XML_TAG_ROW]
    if not rows:
        raise FormatError(
            "the LabSpec XML export holds no LSX_Row element",
            format_name="horiba-labspec",
        )

    axis, unit, signal_type = _axis(tree)
    arrays = [_numbers(row.text) for row in rows]
    for index, values in enumerate(arrays):
        if values.size != axis.size:
            raise FormatError(
                f"row {index} holds {values.size} values, the axis holds {axis.size}",
                format_name="horiba-labspec",
            )

    y = np.asarray(arrays, dtype=np.float64).T
    if y.shape[1] == 1:
        y = y[:, 0]
    reversed_axis = axis.size > 1 and axis[0] > axis[-1]
    if reversed_axis:
        axis = axis[::-1].copy()
        y = y[..., ::-1].copy()

    metadata = Metadata()
    metadata["labspec.layout"] = "xml"
    metadata["labspec.spectrum_count"] = len(rows)
    metadata["labspec.xml.rows"] = len(rows)
    metadata["labspec.xml.row_order"] = "file order"
    metadata["labspec.xml.signal_type"] = signal_type
    metadata["labspec.xml.axis_unit"] = unit
    metadata["x.unit"] = unit
    if reversed_axis:
        metadata["x.reversed"] = True
    if tree is not None:
        _read_tree_metadata(tree, metadata)
    _read_navigation(tree, metadata, len(rows))

    return Dataset.from_arrays(
        axis,
        y,
        unit=unit,
        label="axis",
        metadata=metadata,
        provenance=Provenance(
            format_name="horiba-labspec",
            producer="Horiba LabSpec",
            source_path=source_path,
            notes=("LabSpec XML export",),
        ),
    )


def _axis(tree: ET.Element | None) -> tuple[np.ndarray, str | None, str]:
    """The signal axis, its unit and the declared signal type."""
    axis_root: ET.Element | None = None
    if tree is not None:
        container = _child_by_id(tree, XML_ID_AXIS_CONTAINER)
        if container is None:
            container = _by_id(tree, XML_ID_AXIS_CONTAINER)
        if container is not None:
            axis_root = _child_by_id(container, XML_ID_AXIS_ROOT)
            if axis_root is None:
                axis_root = _by_id(container, XML_ID_AXIS_ROOT)
        if axis_root is None:
            axis_root = _by_id(tree, XML_ID_AXIS_ROOT)
    if axis_root is None:
        raise FormatError(
            "the LabSpec XML export holds no axis tree",
            format_name="horiba-labspec",
        )

    signal = _child_by_id(axis_root, XML_ID_SIGNAL_AXIS)
    if signal is None:
        signal = _by_id(axis_root, XML_ID_SIGNAL_AXIS)
    if signal is None:
        raise FormatError(
            "the LabSpec XML export holds no signal axis",
            format_name="horiba-labspec",
        )
    array = _child_by_id(signal, XML_ID_AXIS_ARRAY)
    if array is None:
        array = _by_id(signal, XML_ID_AXIS_ARRAY)
    if array is None or not (array.text or "").strip():
        raise FormatError(
            "the LabSpec XML signal axis holds no values",
            format_name="horiba-labspec",
        )
    values = _numbers(array.text)
    if values.size < 2:
        raise FormatError(
            "the LabSpec XML signal axis holds fewer than two values",
            format_name="horiba-labspec",
        )

    units = _child_by_id(signal, XML_ID_UNITS)
    if units is None:
        units = _by_id(signal, XML_ID_UNITS)
    signal_type = ""
    declared = _child_by_id(axis_root, XML_ID_SIGNAL_TYPE)
    if declared is not None:
        name = _child_by_id(declared, XML_ID_NAME)
        if name is not None and name.text:
            signal_type = name.text.strip()
    return values, _unit(units.text if units is not None else ""), signal_type


def _read_tree_metadata(tree: ET.Element, metadata: Metadata) -> None:
    """Flatten the metadata tree into string key/value pairs."""
    title = _child_by_id(tree, XML_ID_TITLE)
    if title is not None and title.text:
        metadata["labspec.xml.title"] = title.text.strip()
    measurement = _child_by_id(tree, XML_ID_MEASUREMENT_TYPE)
    if measurement is not None and measurement.text:
        metadata["labspec.xml.measurement_type"] = measurement.text.strip()

    root = _child_by_id(tree, XML_ID_METADATA_ROOT)
    if root is None:
        return
    sections = {
        XML_ID_DATE: "date",
        XML_ID_SETUP: "experimental_setup",
        XML_ID_FILE_INFO: "file_information",
    }
    for section_id, section_name in sections.items():
        section = _by_id(root, section_id)
        if section is None:
            continue
        for entry in section:
            key = None
            first = None
            second = None
            for child in entry:
                identifier = child.get(XML_ATTR_ID)
                if identifier == XML_ID_KEY:
                    key = (child.text or "").strip()
                elif identifier == XML_ID_VALUE1:
                    first = (child.text or "").strip()
                elif identifier == XML_ID_VALUE2:
                    second = (child.text or "").strip()
            if not key:
                continue
            value = second if key in XML_SECOND_VALUE_KEYS and second else (first or second)
            if value:
                metadata[f"labspec.xml.{section_name}.{key}"] = value


def _read_navigation(tree: ET.Element | None, metadata: Metadata, rows: int) -> None:
    """Keep the navigation axes of a map as arrays, without reshaping data."""
    if tree is None:
        return
    container = _child_by_id(tree, XML_ID_AXIS_CONTAINER)
    if container is None:
        container = _by_id(tree, XML_ID_AXIS_CONTAINER)
    axis_root = _child_by_id(container, XML_ID_AXIS_ROOT) if container is not None else None
    if axis_root is None:
        axis_root = _by_id(tree, XML_ID_AXIS_ROOT)
    if axis_root is None:
        return

    navigation: dict[str, dict[str, object]] = {}
    for identifier, name in ((XML_ID_NAV1, "nav1"), (XML_ID_NAV2, "nav2")):
        element = _child_by_id(axis_root, identifier)
        if element is None:
            continue
        values = _child_by_id(element, XML_ID_AXIS_ARRAY)
        if values is None or not (values.text or "").strip():
            continue
        array = _numbers(values.text)
        units = _child_by_id(element, XML_ID_UNITS)
        navigation[name] = {
            "values": [float(value) for value in array],
            "unit": (units.text or "").strip() if units is not None else None,
        }
    if navigation:
        metadata["labspec.xml.navigation"] = navigation
        sizes = [len(entry["values"]) for entry in navigation.values()]
        product = int(np.prod(sizes)) if sizes else 0
        metadata["labspec.xml.navigation_rows"] = rows
        metadata["labspec.xml.navigation_matches_rows"] = product == rows


def _numbers(text: str | None) -> np.ndarray:
    """Space-separated numbers of an element body."""
    if not text:
        return np.empty(0, dtype=np.float64)
    normalised = text.replace(",", " ").replace(";", " ")
    try:
        return np.asarray([float(token) for token in normalised.split()], dtype=np.float64)
    except ValueError as exc:
        raise FormatError(
            f"the LabSpec XML export holds a non-numeric value ({exc})",
            format_name="horiba-labspec",
        ) from exc


def _unit(raw: str) -> str | None:
    """Normalise a LabSpec axis unit into our vocabulary."""
    text = raw.strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered.endswith(XML_ABSOLUTE_WAVENUMBER_SUFFIX):
        lowered = lowered[: -len(XML_ABSOLUTE_WAVENUMBER_SUFFIX)].strip()
    return UNIT_ALIASES.get(lowered, text)


def _first(root: ET.Element, tag: str) -> ET.Element | None:
    for element in root.iter():
        if _local(element.tag) == tag:
            return element
    return None


def _by_id(root: ET.Element, identifier: str) -> ET.Element | None:
    for element in root.iter():
        if element is root:
            continue
        if element.get(XML_ATTR_ID) == identifier:
            return element
    return None


def _child_by_id(root: ET.Element, identifier: str) -> ET.Element | None:
    """The first direct child carrying the given ``ID``."""
    for element in root:
        if element.get(XML_ATTR_ID) == identifier:
            return element
    return None


def _local(tag: str) -> str:
    """The local name of a tag, without an XML namespace."""
    return tag.rsplit("}", 1)[-1]


__all__ = ["looks_like_xml", "parse_labspec_xml"]
