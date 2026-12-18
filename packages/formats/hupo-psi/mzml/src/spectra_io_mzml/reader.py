"""Read MS1 spectra from an mzML document.

mzML is the HUPO PSI XML format for mass spectra. Only the first MS level is
read: every ``spectrum`` whose MS level is 1 becomes a spectrum in the Dataset,
MS2 and higher levels are skipped. Binary arrays are decoded with the standard
library (``base64``, ``zlib``) plus numpy; no optional dependency is required.
"""

from __future__ import annotations

import base64
import re
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import (
    Axis,
    Dataset,
    FormatError,
    KnownButRejectedError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    CV_CENTROID,
    CV_FLOAT64,
    CV_INTENSITY_ARRAY,
    CV_MS_LEVEL,
    CV_MZ_ARRAY,
    CV_NO_COMPRESSION,
    CV_PROFILE,
    CV_SCAN_START_TIME,
    CV_ZLIB,
    EXTENSIONS,
    PRECISION_BYTES,
    ROOT_TOKENS,
    SCAN_TIME_MINUTE_UNITS,
    SCAN_TIME_SECOND_UNITS,
    SUPPORTED_MS_LEVEL,
    X_LABEL,
    X_UNIT,
    Y_LABEL,
)

#: The plugin name, also used in provenance and error messages.
FORMAT_NAME = "mzml"

#: Who defines the format.
PRODUCER = "HUPO PSI mzML"

#: Label written when no accuracy cvParam is present.
DEFAULT_COMPRESSION = "none"


def read_mzml(path: Path | str) -> Dataset:
    """Read an ``.mzml`` file into a Dataset."""
    path = Path(path)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise FormatError(
            f"the mzML file is not well-formed XML: {exc}",
            format_name=FORMAT_NAME,
        ) from exc
    return parse_mzml(root, source_path=str(path))


def parse_mzml(root: ET.Element, *, source_path: str | None = None) -> Dataset:
    """Parse a parsed XML tree of an mzML document."""
    groups = _param_groups(root)
    records: list[dict[str, Any]] = []
    for element in root.iter():
        if _local(element.tag) != "spectrum":
            continue
        record = _spectrum(element, groups)
        if record is not None:
            records.append(record)

    if not records:
        levels = _document_ms_levels(root, groups)
        if any(level > SUPPORTED_MS_LEVEL for level in levels):
            highest = max(levels)
            raise KnownButRejectedError(
                f"the mzML file only contains MS{highest} spectra; spectra-io reads MS1 only",
                format_name=FORMAT_NAME,
                reason="MS2 and higher mzML spectra are out of scope for 1.0.0.",
                suggestion="Use msconvert to export the MS1 spectra to CSV.",
                candidates=("mzml-beyond-ms1",),
            )
        raise FormatError(
            "the mzML file holds no MS1 spectrum",
            format_name=FORMAT_NAME,
        )

    reordered = False
    for record in records:
        reordered = _ascending(record) or reordered

    metadata = _metadata(records)
    if reordered:
        metadata["x.reordered"] = True

    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=source_path,
        notes=("mzML XML document", "MS1 spectra only"),
    )

    if len(records) == 1:
        record = records[0]
        return Dataset(
            x=Axis(record["mz"], unit=X_UNIT, label=X_LABEL),
            y=record["intensity"],
            metadata=metadata,
            provenance=provenance,
        )

    if _shared_axis(records):
        matrix = np.column_stack([record["intensity"] for record in records])
        first = records[0]
        return Dataset(
            x=Axis(first["mz"], unit=X_UNIT, label=X_LABEL),
            y=matrix,
            z=Axis(np.arange(matrix.shape[1], dtype=np.float64), label="scan"),
            metadata=metadata,
            provenance=provenance,
        )

    signals = tuple(
        Signal(
            values=record["intensity"],
            dims=("x",),
            coords={"x": Axis(record["mz"], unit=X_UNIT, label=X_LABEL)},
            name=f"scan {index + 1}",
        )
        for index, record in enumerate(records)
    )
    return Dataset.from_signals(signals, metadata=metadata, provenance=provenance)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like an mzML document with MS1 content.

    A document whose visible spectra are all MS2 or higher is left to the
    ``mzml-beyond-ms1`` rejection. When the head is too short to contain an MS
    level, the reader still claims the file and decides after parsing.
    """
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    if not any(token in head for token in ROOT_TOKENS):
        return False
    levels = _head_ms_levels(head)
    return not levels or SUPPORTED_MS_LEVEL in levels


def _head_ms_levels(head: bytes) -> set[int]:
    """MS levels visible in the first bytes of an mzML document."""
    levels: set[int] = set()
    for tag in re.findall(rb"<cvParam\b[^>]*>", head, flags=re.IGNORECASE):
        lowered = tag.lower()
        if b"ms:1000511" not in lowered and b'name="ms level"' not in lowered:
            continue
        value = re.search(rb'value="([^"]+)"', tag)
        if value is not None:
            try:
                levels.add(int(float(value.group(1))))
            except ValueError:
                pass
    return levels


def _spectrum(element: ET.Element, groups: dict[str, dict[str, str]]) -> dict[str, Any] | None:
    """One MS1 spectrum, or None when the element is not an MS1 spectrum."""
    params = _merged_params(element, groups)
    level = params.get(CV_MS_LEVEL)
    if level is None or int(_as_float(level)) != SUPPORTED_MS_LEVEL:
        return None

    expected = int(element.attrib.get("defaultArrayLength", 0) or 0)
    arrays = _binary_arrays(element, groups)
    if "mz" not in arrays or "intensity" not in arrays:
        return None

    mz, compression = _decode_array(arrays["mz"], expected)
    intensity, _ = _decode_array(arrays["intensity"], expected)
    if mz.size != intensity.size:
        raise FormatError(
            f"spectrum {element.attrib.get('id', '?')!r} has {mz.size} m/z values "
            f"but {intensity.size} intensities",
            format_name=FORMAT_NAME,
        )

    return {
        "id": element.attrib.get("id"),
        "mz": mz,
        "intensity": intensity,
        "compression": compression,
        "spectrum_type": (
            "centroid" if CV_CENTROID in params else "profile" if CV_PROFILE in params else None
        ),
        "retention_time_s": _retention_time(element),
    }


def _binary_arrays(
    element: ET.Element, groups: dict[str, dict[str, str]]
) -> dict[str, tuple[str, bool, int]]:
    """Binary payloads by role: (text, zlib compressed, bit precision)."""
    arrays: dict[str, tuple[str, bool, int]] = {}
    for container in element:
        if _local(container.tag) != "binaryDataArrayList":
            continue
        for binary in container:
            if _local(binary.tag) != "binaryDataArray":
                continue
            params = _merged_params(binary, groups)
            if CV_MZ_ARRAY in params:
                role = "mz"
            elif CV_INTENSITY_ARRAY in params:
                role = "intensity"
            else:
                continue
            payload = _first(binary, "binary")
            if payload is None or not (payload.text or "").strip():
                continue
            compressed = CV_ZLIB in params and CV_NO_COMPRESSION not in params
            precision = 64 if CV_FLOAT64 in params else 32
            arrays[role] = (payload.text.strip(), compressed, precision)
    return arrays


def _decode_array(payload: tuple[str, bool, int], expected: int) -> tuple[np.ndarray, str]:
    """Decode one base64 payload, optionally zlib compressed, into float64."""
    text, compressed, precision = payload
    try:
        raw = base64.b64decode(text)
        if compressed:
            raw = zlib.decompress(raw)
    except (ValueError, zlib.error) as exc:
        raise FormatError(
            f"an mzML binary array cannot be decoded: {exc}",
            format_name=FORMAT_NAME,
        ) from exc

    if expected and len(raw) != expected * PRECISION_BYTES[precision]:
        other = 64 if precision == 32 else 32
        if len(raw) == expected * PRECISION_BYTES[other]:
            precision = other
    if len(raw) % PRECISION_BYTES[precision]:
        raise FormatError(
            "an mzML binary array does not hold a whole number of values",
            format_name=FORMAT_NAME,
        )

    dtype = "<f8" if precision == 64 else "<f4"
    values = np.frombuffer(raw, dtype=dtype).astype(np.float64)
    if expected and values.size != expected:
        raise FormatError(
            f"an mzML binary array holds {values.size} values, expected {expected}",
            format_name=FORMAT_NAME,
        )
    return values, "zlib" if compressed else DEFAULT_COMPRESSION


def _retention_time(element: ET.Element) -> float | None:
    """Scan start time in seconds, when the spectrum declares one."""
    for candidate in element.iter():
        if _local(candidate.tag) != "cvParam":
            continue
        if candidate.attrib.get("accession") != CV_SCAN_START_TIME:
            continue
        try:
            value = float(candidate.attrib.get("value", ""))
        except ValueError:
            continue
        unit = candidate.attrib.get("unitName") or candidate.attrib.get("unitAccession") or ""
        if unit in SCAN_TIME_MINUTE_UNITS:
            value *= 60.0
        elif unit in SCAN_TIME_SECOND_UNITS or not unit:
            pass
        return value
    return None


def _param_groups(root: ET.Element) -> dict[str, dict[str, str]]:
    """Every ``referenceableParamGroup`` by id, so shared cvParams resolve."""
    groups: dict[str, dict[str, str]] = {}
    for element in root.iter():
        if _local(element.tag) != "referenceableParamGroup":
            continue
        identifier = element.attrib.get("id")
        if identifier:
            groups[identifier] = _direct_cv_params(element)
    return groups


def _merged_params(element: ET.Element, groups: dict[str, dict[str, str]]) -> dict[str, str]:
    """cvParams of one element, including the groups it references."""
    params: dict[str, str] = {}
    for child in element:
        if _local(child.tag) != "referenceableParamGroupRef":
            continue
        referenced = groups.get(child.attrib.get("ref", ""))
        if referenced:
            params.update(referenced)
    params.update(_direct_cv_params(element))
    return params


def _direct_cv_params(element: ET.Element) -> dict[str, str]:
    """cvParam accession -> value for the direct children of one element."""
    params: dict[str, str] = {}
    for child in element:
        if _local(child.tag) != "cvParam":
            continue
        accession = child.attrib.get("accession")
        if accession:
            params[accession] = child.attrib.get("value", "")
    return params


def _document_ms_levels(root: ET.Element, groups: dict[str, dict[str, str]]) -> list[int]:
    """Every declared MS level in the document, ignoring unparsable values."""
    levels: list[int] = []
    for element in root.iter():
        if _local(element.tag) != "spectrum":
            continue
        value = _merged_params(element, groups).get(CV_MS_LEVEL)
        if value is None:
            continue
        try:
            levels.append(int(float(value)))
        except ValueError:
            continue
    return levels


def _metadata(records: list[dict[str, Any]]) -> Metadata:
    metadata = Metadata()
    metadata["x.unit"] = X_UNIT
    metadata["y.label"] = Y_LABEL
    metadata["mzml.n_spectra"] = len(records)
    metadata["mzml.ms_level"] = SUPPORTED_MS_LEVEL
    compressed = any(record["compression"] == "zlib" for record in records)
    metadata["mzml.compression"] = "zlib" if compressed else DEFAULT_COMPRESSION
    if records[0]["id"]:
        metadata["mzml.id"] = records[0]["id"]
    if records[0]["spectrum_type"]:
        metadata["mzml.spectrum_type"] = records[0]["spectrum_type"]

    times = [record["retention_time_s"] for record in records]
    if all(value is not None for value in times):
        metadata["mzml.retention_times_s"] = [float(value) for value in times]
        metadata["mzml.retention_time_s"] = float(times[0])
    return metadata


def _ascending(record: dict[str, Any]) -> bool:
    """Order one spectrum by ascending m/z; True when it was reordered."""
    mz = record["mz"]
    if mz.size < 2 or np.all(np.diff(mz) > 0):
        return False
    order = np.argsort(mz, kind="stable")
    record["mz"] = mz[order]
    record["intensity"] = record["intensity"][order]
    return True


def _shared_axis(records: list[dict[str, Any]]) -> bool:
    """True when every spectrum shares the same m/z axis."""
    first = records[0]["mz"]
    return all(
        record["mz"].size == first.size and np.array_equal(record["mz"], first)
        for record in records
    )


def _as_float(text: str) -> float:
    try:
        return float(text)
    except ValueError as exc:
        raise FormatError(
            f"an mzML MS level is not numeric: {text!r}",
            format_name=FORMAT_NAME,
        ) from exc


def _first(root: ET.Element, tag: str) -> ET.Element | None:
    for element in root.iter():
        if _local(element.tag) == tag:
            return element
    return None


def _local(tag: Any) -> str:
    """Local name of an ElementTree tag, without its namespace."""
    return str(tag).rsplit("}", 1)[-1]


__all__ = ["detect", "parse_mzml", "read_mzml"]
