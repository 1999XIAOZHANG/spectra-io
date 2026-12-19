"""Read SpecsLab 2 XML files.

SpecsLab 2 serializes its measurement tree with a CORBA XML serializer, so the
document is not a vendor schema: every element is a type (``sequence``,
``struct``, ``double``, ``string``, ``ulong``, ``boolean``, ``enum``, ``any``),
a ``name`` attribute says which field a value belongs to, and
``type_name``/``type_id`` describe the serialized record.

The reader therefore works in two passes:

1. decode the value tree into lists (sequences) and dicts (structs), keeping
   the declared type of every struct;
2. pick out the ``RegionGroup`` / ``RegionData`` records, turn each region into
   one signal and read the counts stored under ``cycles/scans/counts``.

The energy axis is not stored in the file: it is rebuilt from the scan
parameters of a region (``excitation_energy``, ``kinetic_energy``,
``scan_delta``) and stored in ascending order, because the data model requires
an increasing axis while XPS scans run from high to low energy.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import (
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    ANY_TAG,
    ATTR_NAME,
    ATTR_TYPE_NAME,
    AXIS_BINDING_ENERGY,
    AXIS_INDEX,
    AXIS_KINETIC_ENERGY,
    AXIS_UNITS,
    BINDING_ENERGY_OFFSET,
    BOOLEAN_TAG,
    ELEMENT_KEY,
    FIELD_ANALYSIS_METHOD,
    FIELD_ANALYZER_INFO,
    FIELD_ANALYZER_LENS,
    FIELD_ANALYZER_SLIT,
    FIELD_COMPACT_CYCLES,
    FIELD_COUNTS,
    FIELD_CURVES_PER_SCAN,
    FIELD_CYCLES,
    FIELD_DETECTORS,
    FIELD_DWELL_TIME,
    FIELD_EFFECTIVE_WORKFUNCTION,
    FIELD_ENERGY,
    FIELD_EXCITATION_ENERGY,
    FIELD_EXCITATIONS,
    FIELD_KINETIC_ENERGY,
    FIELD_KINETIC_ENERGY_BASE,
    FIELD_MCD_HEAD,
    FIELD_MCD_TAIL,
    FIELD_NAME,
    FIELD_PASS_ENERGY,
    FIELD_REGION,
    FIELD_SCAN_DELTA,
    FIELD_SCAN_MODE,
    FIELD_SCANS,
    FIELD_SOURCE_INFO,
    FIELD_TRANSMISSION,
    FIELD_VALUES_PER_CURVE,
    FLOAT_TAGS,
    INTEGER_TAGS,
    MARKERS,
    NAME_SEPARATOR,
    REGION_DATA_PREFIX,
    REGION_DATA_TYPE,
    REGION_GROUP_PREFIX,
    REGION_GROUP_TYPE,
    SEQUENCE_TAGS,
    SERIALIZER_VERSION_PATTERN,
    SPECSLAB_VERSION_PATTERN,
    STRING_TAGS,
    STRUCT_TAG,
    TYPE_KEY,
    VERSION_HEAD_BYTES,
)

#: The format key, used in errors and provenance.
FORMAT_NAME = "specs-xml"

#: A decoded region: the group struct that contains it, plus the region struct.
Region = tuple[dict[str, Any] | None, dict[str, Any]]


def read_specs_xml(path: Path | str) -> Dataset:
    """Read a SpecsLab 2 XML file into a Dataset."""
    path = Path(path)
    return parse_specs_xml(path.read_bytes(), source_path=str(path))


def parse_specs_xml(text: str | bytes, *, source_path: str | None = None) -> Dataset:
    """Parse the text or bytes of a SpecsLab 2 XML document."""
    head = _head_text(text)
    root, tree = _parse_document(text)
    declarations = _collect_regions(tree)
    if not declarations:
        raise FormatError(
            "the SpecsLab 2 document holds no RegionGroup/RegionData records",
            format_name=FORMAT_NAME,
        )

    readings = [_read_region(group, region) for group, region in declarations]
    readings.sort(key=lambda item: item["sort_key"])
    signals, records = _build_signals(readings)

    axis_kinds = {record["axis_kind"] for record in records}
    axis_kind = axis_kinds.pop() if len(axis_kinds) == 1 else "mixed"
    unit = AXIS_UNITS.get(axis_kind)
    serializer_version = _first_match(SERIALIZER_VERSION_PATTERN, head)
    specslab_version = _first_match(SPECSLAB_VERSION_PATTERN, head)

    metadata = Metadata(
        {
            "specs.region_count": len(signals),
            "specs.region_groups": _unique(record["group"] for record in records),
            "specs.regions": records,
            "specs.serializer_version": serializer_version,
            "specs.specslab_version": specslab_version,
            "specs.axis_kind": axis_kind,
            "specs.axis_unit": unit,
            "specs.axis_reversed": records[0]["axis_reversed"],
            "specs.document_element": _local_name(root.tag),
            "specs.synthetic_only": True,
            "x.unit": unit,
        }
    )

    notes = ["CORBA XMLSerializer2 document written by SpecsLab 2"]
    if serializer_version:
        notes.append(f"serializer version {serializer_version}")
    if specslab_version:
        notes.append(f"SpecsLab 2 version {specslab_version}")
    notes.append("structure facts from pynxtools-xps (Apache-2.0, track A)")

    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer="SPECS SpecsLab 2",
        source_path=source_path,
        spec_revision=(
            f"XMLSerializer2 {serializer_version}" if serializer_version else "XMLSerializer2"
        ),
        notes=tuple(notes),
    )
    return Dataset(signals=tuple(signals), metadata=metadata, provenance=provenance)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head carries all three SpecsLab 2 markers.

    The suffix is deliberately ignored: ``.xml`` is shared with two other
    plugins, so only content evidence may claim a file.
    """
    return all(marker in head for marker in MARKERS)


def _parse_document(text: str | bytes) -> tuple[ET.Element, Any]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise FormatError(
            f"cannot parse the SpecsLab 2 XML: {exc}",
            format_name=FORMAT_NAME,
        ) from exc
    return root, _decode(root)


def _head_text(text: str | bytes) -> str:
    if isinstance(text, bytes):
        return text[:VERSION_HEAD_BYTES].decode("utf-8", errors="replace")
    return text[:VERSION_HEAD_BYTES]


def _first_match(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1) if match else None


def _local_name(tag: Any) -> str:
    name = str(tag)
    if "}" in name:
        name = name.rsplit("}", 1)[-1]
    return name.rsplit(":", 1)[-1]


def _decode(element: ET.Element) -> Any:
    """Decode one serialized value into plain Python data."""
    tag = _local_name(element.tag)
    if tag in SEQUENCE_TAGS:
        return [_decode(child) for child in element]
    if tag == STRUCT_TAG:
        return _decode_struct(element)
    if tag == ANY_TAG:
        children = list(element)
        if not children:
            return _decode_scalar(element, tag)
        if len(children) == 1:
            return _decode(children[0])
        return [_decode(child) for child in children]
    if tag in STRING_TAGS or tag in INTEGER_TAGS or tag in FLOAT_TAGS or tag == BOOLEAN_TAG:
        return _decode_scalar(element, tag)
    if len(element):
        return _decode_struct(element)
    return _decode_scalar(element, tag)


def _decode_struct(element: ET.Element) -> dict[str, Any]:
    """Decode a ``struct`` into a dict keyed by the field names it declares."""
    record: dict[str, Any] = {}
    type_name = element.get(ATTR_TYPE_NAME)
    if type_name:
        record[TYPE_KEY] = type_name
    own_name = element.get(ATTR_NAME)
    if own_name:
        record[ELEMENT_KEY] = own_name
    for child in element:
        key = child.get(ATTR_NAME) or child.get(ATTR_TYPE_NAME) or _local_name(child.tag)
        record[_unique_key(record, key)] = _decode(child)
    return record


def _unique_key(record: dict[str, Any], key: str) -> str:
    if key not in record:
        return key
    index = 2
    while f"{key}#{index}" in record:
        index += 1
    return f"{key}#{index}"


def _decode_scalar(element: ET.Element, tag: str) -> Any:
    text = (element.text or "").strip()
    if tag in STRING_TAGS:
        return text
    if tag == BOOLEAN_TAG:
        return text.lower() not in ("", "0", "false", "no")
    if tag in INTEGER_TAGS or tag in FLOAT_TAGS:
        tokens = text.split()
        if not tokens:
            return None
        numbers = [_to_number(token, tag) for token in tokens]
        return numbers[0] if len(numbers) == 1 else numbers
    return text


def _to_number(token: str, tag: str) -> int | float:
    try:
        return int(token) if tag in INTEGER_TAGS else float(token)
    except ValueError:
        try:
            return float(token)
        except ValueError as exc:
            raise FormatError(
                f"<{tag}> holds the non-numeric value {token!r}",
                format_name=FORMAT_NAME,
            ) from exc


def _iter_dicts(
    node: Any, ancestors: tuple[dict[str, Any], ...] = ()
) -> Iterator[tuple[dict[str, Any], tuple[dict[str, Any], ...]]]:
    """Yield every decoded struct together with the structs that contain it."""
    if isinstance(node, dict):
        yield node, ancestors
        for value in node.values():
            yield from _iter_dicts(value, ancestors + (node,))
    elif isinstance(node, list):
        for item in node:
            yield from _iter_dicts(item, ancestors)


def _own_name(node: dict[str, Any]) -> str:
    name = node.get(FIELD_NAME)
    return name.strip() if isinstance(name, str) else ""


def _is_region_group(node: dict[str, Any]) -> bool:
    if node.get(TYPE_KEY) == REGION_GROUP_TYPE:
        return True
    return _own_name(node).startswith(REGION_GROUP_PREFIX)


def _is_region(node: dict[str, Any]) -> bool:
    if node.get(TYPE_KEY) == REGION_DATA_TYPE:
        return True
    return _own_name(node).startswith(REGION_DATA_PREFIX)


def _collect_regions(tree: Any) -> list[Region]:
    """Every region of the document, with the group that contains it."""
    regions: list[Region] = []
    for node, ancestors in _iter_dicts(tree):
        if not _is_region(node):
            continue
        group = next((item for item in reversed(ancestors) if _is_region_group(item)), None)
        regions.append((group, node))
    return regions


def _group_label(group: dict[str, Any] | None) -> str:
    if group is None:
        return ""
    label = _own_name(group)
    if label.startswith(REGION_GROUP_PREFIX):
        label = label[len(REGION_GROUP_PREFIX) :]
    if label.strip():
        return label.strip()
    element = group.get(ELEMENT_KEY)
    if isinstance(element, str) and element.strip():
        return element.strip()
    return REGION_GROUP_TYPE


def _region_label(region: dict[str, Any]) -> str:
    label = _own_name(region)
    if label.startswith(REGION_DATA_PREFIX):
        label = label[len(REGION_DATA_PREFIX) :]
    if label.strip():
        return label.strip()
    element = region.get(ELEMENT_KEY)
    if isinstance(element, str) and element.strip():
        return element.strip()
    return REGION_DATA_TYPE


def _sort_key(label: str) -> tuple[tuple[int, Any], ...]:
    """Natural sort key: numbers compare as numbers, text case-insensitively."""
    parts = re.split(r"(\d+)", label)
    return tuple((0, int(part)) if part.isdigit() else (1, part.lower()) for part in parts if part)


def _read_region(group: dict[str, Any] | None, region: dict[str, Any]) -> dict[str, Any]:
    """Read one RegionData record into counts, an axis and its metadata."""
    group_label = _group_label(group)
    label = _region_label(region)
    definition = region.get(FIELD_REGION)
    definition = definition if isinstance(definition, dict) else {}

    values_per_curve = _as_int(definition.get(FIELD_VALUES_PER_CURVE))
    curves_per_scan = _as_int(definition.get(FIELD_CURVES_PER_SCAN))
    if curves_per_scan is None:
        curves_per_scan = 1
    expected_points = values_per_curve * curves_per_scan if values_per_curve else None

    raw, scans_used, scans_skipped = _region_counts(region)
    if not raw.size:
        raise FormatError(f"region {label!r} holds no counts", format_name=FORMAT_NAME)
    head = _as_int(region.get(FIELD_MCD_HEAD)) or 0
    tail = _as_int(region.get(FIELD_MCD_TAIL)) or 0
    counts, channels = _deinterleave(
        raw,
        expected_points,
        head,
        tail,
        label=label,
        declared_channels=len(_detectors(region)),
    )

    axis_values, axis_kind, descending = _energy_axis(definition, counts.size)
    if descending:
        axis_values = axis_values[::-1]
        counts = counts[::-1]
    axis = Axis(
        np.asarray(axis_values, dtype=np.float64), unit=AXIS_UNITS.get(axis_kind), label=axis_kind
    )

    record = {
        "name": label,
        "group": group_label,
        "n_points": int(counts.size),
        "axis_kind": axis_kind,
        "axis_reversed": descending,
        "scan_mode": _scan_mode(definition),
        "excitation_energy": _as_float(definition.get(FIELD_EXCITATION_ENERGY)),
        "kinetic_energy": _as_float(definition.get(FIELD_KINETIC_ENERGY)),
        "kinetic_energy_base": _as_float(definition.get(FIELD_KINETIC_ENERGY_BASE)),
        "scan_delta": _as_float(definition.get(FIELD_SCAN_DELTA)),
        "dwell_time": _as_float(definition.get(FIELD_DWELL_TIME)),
        "pass_energy": _as_float(definition.get(FIELD_PASS_ENERGY)),
        "effective_workfunction": _as_float(definition.get(FIELD_EFFECTIVE_WORKFUNCTION)),
        "curves_per_scan": curves_per_scan,
        "values_per_curve": values_per_curve,
        "scans_used": scans_used,
        "scans_skipped": scans_skipped,
        "detector_channels": channels,
        "mcd_head": head,
        "mcd_tail": tail,
        "analysis_method": _as_text(definition.get(FIELD_ANALYSIS_METHOD)),
        "analyzer": _analyzer_name(region),
        "analyzer_lens": _as_text(definition.get(FIELD_ANALYZER_LENS)),
        "analyzer_slit": _as_text(definition.get(FIELD_ANALYZER_SLIT)),
        "excitation_source": _excitation_source(region),
        "transmission_points": len(_numbers(region.get(FIELD_TRANSMISSION))),
    }
    return {
        "values": counts,
        "axis": axis,
        "record": record,
        "sort_key": (_sort_key(group_label), _sort_key(label)),
    }


def _build_signals(
    readings: list[dict[str, Any]],
) -> tuple[list[Signal], list[dict[str, Any]]]:
    """Give every region a unique name and collect the metadata records."""
    labels = [item["record"]["name"] for item in readings]
    occurrences = Counter(label.lower() for label in labels)
    signals: list[Signal] = []
    records: list[dict[str, Any]] = []
    used: set[str] = set()
    for item in readings:
        record = item["record"]
        name = _unique_region_name(record, occurrences, used)
        record["name"] = name
        signals.append(
            Signal(
                values=item["values"],
                dims=("x",),
                coords={"x": item["axis"]},
                role=ROLE_SAMPLE,
                name=name,
            )
        )
        records.append(record)
    return signals, records


def _unique_region_name(
    record: dict[str, Any],
    occurrences: Counter[str],
    used: set[str],
) -> str:
    label = record["name"]
    name = label
    if occurrences[label.lower()] > 1 and record["group"]:
        name = f"{label}{NAME_SEPARATOR}{record['group']}"
    candidate = name
    index = 2
    while candidate.lower() in used:
        candidate = f"{name} #{index}"
        index += 1
    used.add(candidate.lower())
    return candidate


def _region_counts(region: dict[str, Any]) -> tuple[np.ndarray, int, int]:
    """Sum the counts of every scan; report how many scans were used."""
    arrays: list[np.ndarray] = []
    cycles = region.get(FIELD_CYCLES)
    if isinstance(cycles, list):
        for cycle in cycles:
            if not isinstance(cycle, dict):
                continue
            scans = cycle.get(FIELD_SCANS)
            if not isinstance(scans, list):
                continue
            for scan in scans:
                if not isinstance(scan, dict):
                    continue
                numbers = _numbers(scan.get(FIELD_COUNTS))
                if numbers.size:
                    arrays.append(numbers)
    if not arrays:
        compact = region.get(FIELD_COMPACT_CYCLES)
        if isinstance(compact, list) and compact:
            raise FormatError(
                "compact cycle data is not supported; export the region as normal cycles",
                format_name=FORMAT_NAME,
            )
        return np.empty(0, dtype=np.float64), 0, 0

    sizes = Counter(int(array.size) for array in arrays)
    length = max(sizes, key=lambda size: (sizes[size], size))
    kept = [array for array in arrays if array.size == length]
    return np.sum(np.stack(kept), axis=0), len(kept), len(arrays) - len(kept)


def _deinterleave(
    raw: np.ndarray,
    expected_points: int | None,
    head: int,
    tail: int,
    *,
    label: str,
    declared_channels: int,
) -> tuple[np.ndarray, int]:
    """Combine the interleaved detector channels of one region.

    A multi-channel detector writes one block per channel, and every block
    starts with ``mcd_head`` and ends with ``mcd_tail`` padding values. Without
    a declared point count the values are taken as a single block.
    """
    if not expected_points:
        return raw, 1
    if raw.size == expected_points:
        return raw, 1
    trimmed = expected_points + head + tail
    if raw.size % trimmed == 0:
        channels = raw.size // trimmed
        if declared_channels and channels != declared_channels:
            raise FormatError(
                f"region {label!r} declares {declared_channels} detectors but stores "
                f"{channels} channel blocks",
                format_name=FORMAT_NAME,
            )
        total = np.zeros(expected_points, dtype=np.float64)
        for channel in range(channels):
            block = raw[channel::channels]
            if block.size != trimmed:
                raise FormatError(
                    f"region {label!r} has a truncated detector block",
                    format_name=FORMAT_NAME,
                )
            total += block[head : trimmed - tail]
        return total, channels
    raise FormatError(
        f"region {label!r} stores {raw.size} counts, which does not match "
        f"{expected_points} points with {head}+{tail} padding values",
        format_name=FORMAT_NAME,
    )


def _energy_axis(definition: dict[str, Any], n_points: int) -> tuple[np.ndarray, str, bool]:
    """Rebuild the energy axis from the scan parameters of a region."""
    delta = _as_float(definition.get(FIELD_SCAN_DELTA))
    excitation = _as_float(definition.get(FIELD_EXCITATION_ENERGY))
    kinetic = _as_float(definition.get(FIELD_KINETIC_ENERGY))
    base = _as_float(definition.get(FIELD_KINETIC_ENERGY_BASE)) or 0.0
    index = np.arange(n_points, dtype=np.float64)
    if not delta:
        return index, AXIS_INDEX, False
    if excitation is not None and kinetic is not None:
        start = excitation - kinetic + base + BINDING_ENERGY_OFFSET
        return start - delta * index, AXIS_BINDING_ENERGY, True
    if kinetic is not None:
        return kinetic + base + delta * index, AXIS_KINETIC_ENERGY, False
    return index, AXIS_INDEX, False


def _detectors(region: dict[str, Any]) -> list[Any]:
    analyzer = region.get(FIELD_ANALYZER_INFO)
    if not isinstance(analyzer, dict):
        return []
    detectors = analyzer.get(FIELD_DETECTORS)
    return detectors if isinstance(detectors, list) else []


def _analyzer_name(region: dict[str, Any]) -> str | None:
    analyzer = region.get(FIELD_ANALYZER_INFO)
    if not isinstance(analyzer, dict):
        return None
    return _as_text(analyzer.get(FIELD_NAME))


def _excitation_source(region: dict[str, Any]) -> dict[str, Any] | None:
    source = region.get(FIELD_SOURCE_INFO)
    if not isinstance(source, dict):
        return None
    result: dict[str, Any] = {}
    name = _as_text(source.get(FIELD_NAME))
    if name:
        result["name"] = name
    excitations = source.get(FIELD_EXCITATIONS)
    if isinstance(excitations, list):
        energies = [
            _as_float(item.get(FIELD_ENERGY)) for item in excitations if isinstance(item, dict)
        ]
        present = [energy for energy in energies if energy is not None]
        if present:
            result["energies"] = present
    return result or None


def _scan_mode(definition: dict[str, Any]) -> str | None:
    mode = definition.get(FIELD_SCAN_MODE)
    if isinstance(mode, dict):
        return _as_text(mode.get(FIELD_NAME))
    return _as_text(mode)


def _as_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value.strip() or None
    return None


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, list) and value:
        return _as_float(value[0])
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _as_int(value: Any) -> int | None:
    number = _as_float(value)
    return int(number) if number is not None else None


def _numbers(value: Any) -> np.ndarray:
    """Flatten a decoded numeric value into a float array."""
    return np.asarray(list(_floats(value)), dtype=np.float64)


def _floats(value: Any) -> Iterable[float]:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        yield float(value)
    elif isinstance(value, list):
        for item in value:
            yield from _floats(item)


def _unique(values: Iterable[str]) -> list[str]:
    seen: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return seen
