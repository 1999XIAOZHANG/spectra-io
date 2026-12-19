"""Read Bruker AXS BRML powder diffraction files.

A BRML file is one of three containers:

* a ZIP archive with ``Experiment0/RawData*.xml`` members, one per scan;
* a single XML document whose ``Datum`` elements hold comma separated columns;
* a single XML document with a self-describing base64 binary data container.

Every scan becomes one one-dimensional ``Signal``: 2-theta (degrees) against
counts. A file with several scans therefore has several signals; it is never
flattened into an unnamed series.
"""

from __future__ import annotations

import base64
import binascii
import io
import re
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    ATTR_INCREMENT,
    ATTR_MEASUREMENT_POINTS,
    ATTR_START,
    ATTR_STOP,
    ATTR_TIME_PER_STEP,
    BINARY_DATA,
    BINARY_DTYPES,
    BINARY_ENCODING,
    BINARY_ENDIANS,
    COL_COUNTS,
    COL_COUNTS_NORMALISED,
    COL_TWO_THETA,
    DATA_ROUTE,
    DATUM,
    DEFAULT_BINARY_ENDIAN,
    MIN_POINTS,
    NOSCAN_COUNTS_START,
    RAWDATA,
    SCALE_AXIS_INFO,
    SCAN_INFORMATION,
    ZIP_MAGIC,
)

#: RawData member names inside a ZIP archive, e.g. ``Experiment0/RawData0.xml``.
RAWDATA_RE = re.compile(r"RawData(\d+)\.xml$", re.IGNORECASE)

#: What a damaged ZIP container can raise while the archive is being read.
ZIP_ERRORS = (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError)


def read_brml(path: Path | str) -> Dataset:
    """Read a BRML file into a Dataset."""
    path = Path(path)
    raw = path.read_bytes()
    if raw[: len(ZIP_MAGIC)] == ZIP_MAGIC:
        return _read_archive(path, raw)
    return _read_xml_document(path, raw)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is a BRML ZIP or a RawData XML document."""
    if head[: len(ZIP_MAGIC)] == ZIP_MAGIC:
        if suffix.lower() == ".brml":
            return True
        return b"RawData" in head
    text = head.lstrip()
    if b"<RawData" not in head:
        return False
    return (
        text.startswith(b"<?xml")
        or text.startswith(b"<RawData")
        or b"DataRoute" in head
        or b"BinaryData" in head
    )


def _read_archive(path: Path, raw: bytes) -> Dataset:
    """Read the ZIP sub-form."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = [name for name in archive.namelist() if RAWDATA_RE.search(name)]
            members.sort(key=_member_number)
            if not members:
                raise FormatError(
                    "the BRML archive holds no RawData*.xml member; export the scan as "
                    ".uxd or .xrdml instead",
                    format_name="bruker-brml",
                )

            scans: list[_Scan] = []
            for member in members:
                text = _decode(archive.read(member))
                root = _parse_xml(text, member)
                scans.extend(_scans_from_root(root, source=member))
    except ZIP_ERRORS as exc:
        raise FormatError(
            f"the BRML archive cannot be decompressed: {exc}",
            format_name="bruker-brml",
        ) from exc

    return _dataset(path, scans, container="zip", members=members)


def _read_xml_document(path: Path, raw: bytes) -> Dataset:
    """Read one of the two single XML sub-forms."""
    text = _decode(raw)
    if not text.lstrip().startswith("<"):
        raise FormatError(
            f"{path.name} is not a BRML container: expected a ZIP archive with "
            "RawData*.xml or a RawData XML document; export the pattern as .uxd "
            "or .xrdml instead",
            format_name="bruker-brml",
        )
    root = _parse_xml(text, path.name)
    scans = _scans_from_root(root, source=path.name)
    container = "xml-binary" if _has_binary_data(root) else "xml"
    return _dataset(path, scans, container=container, members=(path.name,))


def _scans_from_root(root: ElementTree.Element, *, source: str) -> list[_Scan]:
    """Extract every scan from one RawData document."""
    if _local(root.tag) != RAWDATA:
        raise FormatError(
            f"{source} is not a BRML RawData document (root is {_local(root.tag)!r}); "
            "export the pattern as .uxd or .xrdml instead",
            format_name="bruker-brml",
        )

    routes = [element for element in root.iter() if _local(element.tag) == DATA_ROUTE]
    if not routes:
        routes = [root]

    scans: list[_Scan] = []
    for index, route in enumerate(routes):
        name = f"{source}#{index + 1}" if len(routes) > 1 else source
        binary = [element for element in route.iter() if _local(element.tag) == BINARY_DATA]
        if binary:
            for binary_index, element in enumerate(binary):
                scan_name = name if len(binary) == 1 else f"{name}.binary{binary_index + 1}"
                scans.append(_scan_from_binary(element, name=scan_name))
            continue

        info = _first_descendant(route, SCAN_INFORMATION)
        if info is None:
            continue
        if info.get(ATTR_MEASUREMENT_POINTS):
            scan = _scan_from_datums(route, info, name=name)
        else:
            scan = _scan_from_scale_axis(route, info, name=name)
        if scan is not None:
            scans.append(scan)

    if not scans:
        raise FormatError(
            f"{source} has no readable BRML scan: expected MeasurementPoints with "
            "Datum rows, a ScaleAxes block, or a BinaryData element; export the "
            "pattern as .uxd or .xrdml instead",
            format_name="bruker-brml",
        )
    return scans


def _scan_from_datums(
    route: ElementTree.Element,
    info: ElementTree.Element,
    *,
    name: str,
) -> _Scan | None:
    """The scanning form: one comma separated Datum element per point."""
    rows = [
        (element.text or "").strip()
        for element in route
        if _local(element.tag) == DATUM and (element.text or "").strip()
    ]
    if len(rows) < MIN_POINTS:
        return None

    x_values: list[float] = []
    raw_counts: list[float] = []
    normalised: list[float] = []
    for row in rows:
        columns = [part.strip() for part in row.split(",")]
        if len(columns) <= COL_TWO_THETA:
            return None
        x_values.append(_float(columns[COL_TWO_THETA]))
        raw_counts.append(_float(columns[COL_COUNTS]) if len(columns) > COL_COUNTS else np.nan)
        normalised.append(
            _float(columns[COL_COUNTS_NORMALISED])
            if len(columns) > COL_COUNTS_NORMALISED
            else np.nan
        )

    x = np.asarray(x_values, dtype=np.float64)
    y = _pick_counts(raw_counts, normalised)
    return _make_scan(name, x, y, info=info)


def _scan_from_scale_axis(
    route: ElementTree.Element,
    info: ElementTree.Element,
    *,
    name: str,
) -> _Scan | None:
    """The stationary-detector form: Start/Stop/Increment plus one Datum row."""
    axes = _first_descendant(info, SCALE_AXIS_INFO)
    if axes is None:
        return None
    start = _float(axes.get(ATTR_START))
    stop = _float(axes.get(ATTR_STOP))
    increment = _float(axes.get(ATTR_INCREMENT))
    if not np.isfinite(start) or not np.isfinite(stop) or not np.isfinite(increment):
        return None
    if increment == 0:
        return None

    datum = _first_descendant(route, DATUM)
    if datum is None or not (datum.text or "").strip():
        return None
    values = [part.strip() for part in (datum.text or "").split(",")]
    counts = [_float(value) for value in values[NOSCAN_COUNTS_START:]]
    counts = [value for value in counts if np.isfinite(value)]
    if len(counts) < MIN_POINTS:
        return None

    expected = int(round((stop - start) / increment)) + 1
    if expected >= MIN_POINTS and expected <= len(counts):
        counts = counts[:expected]
    x = start + increment * np.arange(len(counts), dtype=np.float64)
    return _make_scan(name, x, np.asarray(counts, dtype=np.float64), info=info)


def _scan_from_binary(element: ElementTree.Element, *, name: str) -> _Scan:
    """Decode a self-describing base64 binary data container."""
    encoding = (element.get("encoding") or "").strip().lower()
    if encoding != BINARY_ENCODING:
        raise FormatError(
            f"unsupported BRML binary data encoding {encoding!r}; expected base64",
            format_name="bruker-brml",
        )
    dtype_text = (element.get("dtype") or "").strip().lower()
    if dtype_text not in BINARY_DTYPES:
        raise FormatError(
            f"the BRML binary data container must declare dtype as one of "
            f"{sorted(BINARY_DTYPES)}; got {dtype_text!r}",
            format_name="bruker-brml",
        )
    endian_text = (element.get("endian") or DEFAULT_BINARY_ENDIAN).strip().lower()
    if endian_text not in BINARY_ENDIANS:
        raise FormatError(
            f"unsupported BRML binary endian {endian_text!r}; expected little or big",
            format_name="bruker-brml",
        )
    payload = "".join((element.text or "").split())
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise FormatError(
            "the BRML binary data container is not valid base64",
            format_name="bruker-brml",
        ) from exc

    dtype = np.dtype(BINARY_ENDIANS[endian_text] + BINARY_DTYPES[dtype_text])
    if len(raw) % (2 * dtype.itemsize):
        raise FormatError(
            "the BRML binary data container must hold (x, y) float pairs",
            format_name="bruker-brml",
        )
    flat = np.frombuffer(raw, dtype=dtype).astype(np.float64)
    if flat.size < 2 * MIN_POINTS:
        raise FormatError(
            "the BRML binary data container holds too few points",
            format_name="bruker-brml",
        )
    return _make_scan(name, flat[0::2], flat[1::2], info=None)


def _make_scan(
    name: str,
    x: np.ndarray,
    y: np.ndarray,
    *,
    info: ElementTree.Element | None,
) -> _Scan:
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    reversed_axis = False
    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[::-1].copy()
        reversed_axis = True
    metadata: dict[str, object] = {"reversed": reversed_axis}
    if info is not None:
        visible = info.get("VisibleName")
        if visible:
            metadata["scan_name"] = visible
        time_per_step = info.get(ATTR_TIME_PER_STEP)
        if time_per_step:
            metadata["time_per_step"] = _float(time_per_step)
    return _Scan(name=name, x=x, y=y, metadata=metadata)


def _pick_counts(raw: list[float], normalised: list[float]) -> np.ndarray:
    """Choose the direct count column, or the normalised one when it varies."""
    raw_array = np.asarray(raw, dtype=np.float64)
    normalised_array = np.asarray(normalised, dtype=np.float64)
    usable = np.all(np.isfinite(normalised_array)) and np.all(np.isfinite(raw_array))
    if usable and np.nanmax(normalised_array) != np.nanmin(normalised_array):
        return normalised_array
    return raw_array


def _dataset(
    path: Path,
    scans: list[_Scan],
    *,
    container: str,
    members: tuple[str, ...] | list[str],
) -> Dataset:
    signals = tuple(
        Signal(
            values=scan.y,
            dims=("x",),
            coords={"x": Axis(scan.x, unit="deg", label="2theta")},
            role="sample",
            name=scan.name,
        )
        for scan in scans
    )
    metadata = Metadata()
    metadata["brml.container"] = container
    metadata["brml.scan_count"] = len(signals)
    metadata["brml.members"] = list(members)
    metadata["brml.two_theta_unit"] = "deg"
    metadata["brml.counts_unit"] = "counts"
    metadata["x.reversed"] = any(scan.metadata.get("reversed") for scan in scans)
    for index, scan in enumerate(scans):
        if "scan_name" in scan.metadata:
            metadata[f"brml.scan.{index}.name"] = scan.metadata["scan_name"]
        if "time_per_step" in scan.metadata:
            metadata[f"brml.scan.{index}.time_per_step"] = scan.metadata["time_per_step"]

    provenance = Provenance(
        format_name="bruker-brml",
        producer="Bruker AXS",
        source_path=str(path),
        notes=("Bruker BRML powder diffraction", f"container={container}"),
    )
    return Dataset(signals=signals, metadata=metadata, provenance=provenance)


def _parse_xml(text: str, source: str) -> ElementTree.Element:
    try:
        return ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise FormatError(
            f"{source} is not well-formed XML: {exc}",
            format_name="bruker-brml",
        ) from exc


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def _has_binary_data(root: ElementTree.Element) -> bool:
    return any(_local(element.tag) == BINARY_DATA for element in root.iter())


def _first_descendant(element: ElementTree.Element, name: str) -> ElementTree.Element | None:
    for child in element.iter():
        if _local(child.tag) == name:
            return child
    return None


def _local(tag: object) -> str:
    text = str(tag)
    return text.rsplit("}", 1)[-1]


def _member_number(name: str) -> tuple[int, str]:
    match = RAWDATA_RE.search(name)
    if match is None:
        return (1 << 30, name)
    return (int(match.group(1)), name)


def _float(value: object) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return float("nan")


class _Scan:
    """One decoded scan, before it becomes a Signal."""

    __slots__ = ("metadata", "name", "x", "y")

    def __init__(
        self,
        *,
        name: str,
        x: np.ndarray,
        y: np.ndarray,
        metadata: dict[str, object],
    ) -> None:
        self.name = name
        self.x = x
        self.y = y
        self.metadata = metadata
