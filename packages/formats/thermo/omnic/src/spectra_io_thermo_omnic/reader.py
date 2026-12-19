"""Read Thermo Fisher OMNIC files (``.spa``, ``.spg``, ``.srs`` and ``.srsx``).

The container is decided by the file signature and the directory contents, not
by the suffix: a ``.spa`` that holds several spectrum headers is a group, and a
group named ``.spa`` is still read as a group. The suffix is compared against
the detected container afterwards and a mismatch is reported in metadata
instead of silently renaming the data.

``.srsx`` is the newer series spelling. It shares the ``Spectral Exte File``
signature and the ``.srs`` payload here; the additional navigation arrays are
not decoded.
"""

from __future__ import annotations

import struct
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_BACKGROUND,
    ROLE_INTERFEROGRAM,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    ANCHOR_TO_DATA,
    ANCHOR_TO_HEADER,
    CONTAINER_SERIES,
    CONTAINER_SPA,
    CONTAINER_SPG,
    CONTAINER_SUFFIXES,
    DATA_UNITS,
    DIRECTORY_ENTRY_SIZE,
    DIRECTORY_OFFSET,
    HEADER_COLLECTION_LENGTH,
    HEADER_DATA_UNITS,
    HEADER_FIRST_X,
    HEADER_HISTORY,
    HEADER_LAST_X,
    HEADER_NBGSCAN,
    HEADER_NSCAN,
    HEADER_NX,
    HEADER_OPTICAL_VELOCITY,
    HEADER_REFERENCE_FREQUENCY,
    HEADER_SCAN_POINTS,
    HEADER_X_UNITS,
    HEADER_ZPD,
    KEY_BACKGROUND_INTERFEROGRAM,
    KEY_COUNT_OFFSET,
    KEY_END,
    KEY_HEADER,
    KEY_HISTORY,
    KEY_INTENSITIES,
    KEY_SAMPLE_INTERFEROGRAM,
    KEY_SPECTRUM_TITLE,
    KEY_USER_TEXT,
    NAME_LENGTH,
    NAME_OFFSET,
    SERIES_ANCHOR,
    SERIES_COLLECTION_LENGTH,
    SERIES_FIRST_Y,
    SERIES_HISTORY,
    SERIES_LAST_Y,
    SERIES_NAME,
    SERIES_NAME_LENGTH,
    SERIES_NY,
    SIGNATURE_SPA,
    SIGNATURE_SRS,
    SPECTRUM_GAP,
    SPECTRUM_TAG_SIZE,
    TIMESTAMP_OFFSET,
    X_UNITS,
)


def read_omnic(path: Path | str) -> Dataset:
    """Read an OMNIC file into a Dataset."""
    path = Path(path)
    buffer = path.read_bytes()
    suffix = path.suffix.lower()

    if buffer[: len(SIGNATURE_SPA)] == SIGNATURE_SPA:
        entries = _walk_key_table(buffer)
        headers = [entry for entry in entries if entry["key"] == KEY_HEADER]
        if len(headers) > 1:
            dataset = _read_spg(buffer, entries, source_path=str(path))
            container = CONTAINER_SPG
        else:
            dataset = _read_spa(buffer, entries, source_path=str(path))
            container = CONTAINER_SPA
    elif buffer[: len(SIGNATURE_SRS)] == SIGNATURE_SRS:
        dataset = _read_srs(buffer, source_path=str(path), suffix=suffix)
        container = CONTAINER_SERIES
    else:
        raise FormatError(
            "not an OMNIC file: expected the Spectral Data File signature",
            format_name="thermo-omnic",
        )

    _tag_container(dataset.metadata, container, suffix)
    return dataset


def _tag_container(metadata: Metadata, container: str, suffix: str) -> None:
    """Record what the bytes say and whether the suffix agrees."""
    metadata["omnic.container"] = container
    metadata["omnic.extension"] = suffix or None
    accepted = CONTAINER_SUFFIXES[container]
    matches = suffix in accepted
    metadata["omnic.extension_matches_content"] = matches
    if suffix and not matches:
        metadata["omnic.extension_mismatch"] = {
            "suffix": suffix,
            "container": container,
            "expected_suffixes": list(accepted),
        }


def _walk_key_table(buffer: bytes) -> list[dict]:
    """Read the 16 byte key/value entries that make up the directory."""
    entries: list[dict] = []
    declared = 0
    if len(buffer) > KEY_COUNT_OFFSET + 2:
        declared = struct.unpack_from("<H", buffer, KEY_COUNT_OFFSET)[0]

    position = DIRECTORY_OFFSET
    while position + DIRECTORY_ENTRY_SIZE <= len(buffer):
        key = buffer[position]
        if key == KEY_END:
            break
        offset, length = struct.unpack_from("<II", buffer, position + 2)
        entries.append({"key": key, "offset": offset, "length": length})
        position += DIRECTORY_ENTRY_SIZE
        if declared and len(entries) >= declared:
            break
    return entries


def _parse_header(buffer: bytes, position: int) -> dict:
    """Decode the spectral header block that starts at the given offset."""
    if position + 24 > len(buffer):
        raise FormatError(
            "the spectral header points outside the file",
            offset=position,
            format_name="thermo-omnic",
        )
    return {
        "position": position,
        "nx": struct.unpack_from("<I", buffer, position + HEADER_NX)[0],
        "x_units": buffer[position + HEADER_X_UNITS],
        "data_units": buffer[position + HEADER_DATA_UNITS],
        "first_x": struct.unpack_from("<f", buffer, position + HEADER_FIRST_X)[0],
        "last_x": struct.unpack_from("<f", buffer, position + HEADER_LAST_X)[0],
        "scan_points": struct.unpack_from("<I", buffer, position + HEADER_SCAN_POINTS)[0],
        "zpd": struct.unpack_from("<I", buffer, position + HEADER_ZPD)[0],
        "n_scans": struct.unpack_from("<I", buffer, position + HEADER_NSCAN)[0],
        "n_background_scans": struct.unpack_from("<I", buffer, position + HEADER_NBGSCAN)[0],
        "collection_length": struct.unpack_from("<I", buffer, position + HEADER_COLLECTION_LENGTH)[
            0
        ],
        "reference_frequency": struct.unpack_from(
            "<f", buffer, position + HEADER_REFERENCE_FREQUENCY
        )[0],
        "optical_velocity": struct.unpack_from("<f", buffer, position + HEADER_OPTICAL_VELOCITY)[0],
    }


def _read_spa(buffer: bytes, entries: list[dict], source_path: str | None) -> Dataset:
    """Read a single spectrum."""
    header_entry = _first(entries, KEY_HEADER)
    data_entry = _first(entries, KEY_INTENSITIES)
    if header_entry is None or data_entry is None:
        raise FormatError(
            "the OMNIC directory has no spectrum header or intensity block",
            format_name="thermo-omnic",
        )

    header = _parse_header(buffer, header_entry["offset"])
    y = _read_intensities(buffer, data_entry)
    x = _axis(header, y.size)

    metadata = _build_metadata(buffer, entries, header)
    metadata.update(_common_metadata(header))
    dataset = _build_dataset(x, y, None, metadata, source_path, "OMNIC .spa single spectrum")
    return _attach_interferograms(buffer, entries, dataset)


def _attach_interferograms(buffer: bytes, entries: list[dict], dataset: Dataset) -> Dataset:
    """Attach sample and background interferograms as extra signals."""
    for key, role, name in (
        (KEY_SAMPLE_INTERFEROGRAM, ROLE_INTERFEROGRAM, "sample"),
        (KEY_BACKGROUND_INTERFEROGRAM, ROLE_BACKGROUND, "background"),
    ):
        entry = _first(entries, key)
        if entry is None or entry["length"] < 4:
            continue
        values = _read_intensities(buffer, entry)
        if values.size == 0:
            continue
        axis = Axis(np.arange(values.size, dtype=np.float64), label="point")
        dataset = dataset.with_signal(
            Signal(
                values=values,
                dims=("x",),
                coords={"x": axis},
                role=role,
                name=name,
            )
        )
    return dataset


def _read_spg(buffer: bytes, entries: list[dict], source_path: str | None) -> Dataset:
    """Read a group of spectra stored in one .spg file."""
    headers = [entry for entry in entries if entry["key"] == KEY_HEADER]
    datas = [entry for entry in entries if entry["key"] == KEY_INTENSITIES]
    titles = [entry for entry in entries if entry["key"] == KEY_SPECTRUM_TITLE]
    if len(headers) != len(datas):
        raise FormatError(
            f"the .spg file has {len(headers)} headers but {len(datas)} data blocks",
            format_name="thermo-omnic",
        )

    spectra: list[np.ndarray] = []
    times: list[float] = []
    labels: list[str] = []
    first_header = None
    for index, header_entry in enumerate(headers):
        header = _parse_header(buffer, header_entry["offset"])
        values = _read_intensities(buffer, datas[index])
        if first_header is None:
            first_header = header
        spectra.append(values)
        if index < len(titles):
            payload = buffer[
                titles[index]["offset"] : titles[index]["offset"] + titles[index]["length"]
            ]
            labels.append(_decode(payload[:256]))
            if len(payload) >= 260:
                times.append(float(struct.unpack_from("<I", payload, 256)[0]))
            else:
                times.append(float(index))
        else:
            labels.append("")
            times.append(float(index))

    if first_header is None:
        raise FormatError("the .spg file has no spectra", format_name="thermo-omnic")

    length = min(values.size for values in spectra)
    spectra = [values[:length] for values in spectra]
    x = _axis(first_header, length)
    y = np.column_stack(spectra)

    z_values = np.asarray(times, dtype=np.float64)
    z_unit = None
    if z_values.size > 1 and z_values.max() > 1e8:
        z_values = z_values - z_values[0]
        z_unit = "s"

    metadata = _build_metadata(buffer, entries, first_header)
    metadata.update(_common_metadata(first_header))
    metadata["omnic.spectrum_count"] = len(spectra)
    titles_found = [label for label in labels if label]
    if titles_found:
        metadata["omnic.spectrum_titles"] = titles_found

    return _build_dataset(
        x,
        y,
        Axis(z_values, unit=z_unit, label="acquisition time"),
        metadata,
        source_path,
        f"OMNIC .spg group of {len(spectra)} spectra",
    )


def _read_srs(buffer: bytes, source_path: str | None, suffix: str) -> Dataset:
    """Read a time series by locating its anchors."""
    anchors: list[int] = []
    start = 0
    while True:
        index = buffer.find(SERIES_ANCHOR, start)
        if index == -1:
            break
        anchors.append(index)
        start = index + 1

    if len(anchors) < 3:
        raise FormatError(
            f"the .srs file has {len(anchors)} anchors, three are needed",
            format_name="thermo-omnic",
        )

    header_position = anchors[0] + ANCHOR_TO_HEADER
    data_position = anchors[2] + ANCHOR_TO_DATA
    header = _parse_header(buffer, header_position)

    count = 0
    if header_position + SERIES_NY + 4 <= len(buffer):
        count = struct.unpack_from("<I", buffer, header_position + SERIES_NY)[0]
    if count <= 0:
        count = 1

    first_y = 0.0
    last_y = 0.0
    if header_position + SERIES_LAST_Y + 4 <= len(buffer):
        first_y = struct.unpack_from("<f", buffer, header_position + SERIES_FIRST_Y)[0]
        last_y = struct.unpack_from("<f", buffer, header_position + SERIES_LAST_Y)[0]

    points = int(header["nx"])
    spectra: list[np.ndarray] = []
    cursor = data_position
    for index in range(count):
        if index > 0:
            cursor += SPECTRUM_GAP
        cursor += SPECTRUM_TAG_SIZE
        if cursor + 4 * points > len(buffer):
            break
        values = np.frombuffer(buffer, dtype="<f4", count=points, offset=cursor).astype(np.float64)
        spectra.append(values)
        cursor += 4 * points

    if not spectra:
        raise FormatError("the .srs file has no spectra", format_name="thermo-omnic")

    x = _axis(header, points)
    y = spectra[0] if len(spectra) == 1 else np.column_stack(spectra)
    z_values = np.linspace(first_y, last_y, len(spectra))

    metadata = Metadata()
    metadata.update(_common_metadata(header))
    metadata["omnic.series_length"] = len(spectra)
    metadata["omnic.series_variant"] = "srsx" if suffix == ".srsx" else "srs"
    if suffix == ".srsx":
        metadata["omnic.navigation_axis_decoded"] = False
    metadata["omnic.collection_length_minutes"] = _float_at(
        buffer, header_position, SERIES_COLLECTION_LENGTH
    )
    history = _read_text(buffer, header_position + SERIES_HISTORY, None)
    if history:
        metadata["omnic.history"] = history
    name = _read_text(buffer, header_position + SERIES_NAME, SERIES_NAME_LENGTH)
    if name:
        metadata["omnic.series_name"] = name

    return _build_dataset(
        x,
        y,
        Axis(z_values, unit="min", label="acquisition time"),
        metadata,
        source_path,
        f"OMNIC .srs series of {len(spectra)} spectra",
    )


def _first(entries: list[dict], key: int) -> dict | None:
    """The first entry with the given key."""
    for entry in entries:
        if entry["key"] == key:
            return entry
    return None


def _read_intensities(buffer: bytes, entry: dict) -> np.ndarray:
    """Read one float32 intensity block."""
    offset = entry["offset"]
    length = entry["length"]
    count = length // 4
    if offset + 4 * count > len(buffer):
        raise FormatError(
            "the intensity block runs past the end of the file",
            offset=offset,
            format_name="thermo-omnic",
        )
    return np.frombuffer(buffer, dtype="<f4", count=count, offset=offset).astype(np.float64)


def _axis(header: dict, count: int) -> np.ndarray:
    """Rebuild the X axis, which OMNIC never stores."""
    if count <= 0:
        return np.zeros(0, dtype=np.float64)
    axis = np.linspace(header["first_x"], header["last_x"], count)
    return axis


def _common_metadata(header: dict) -> Metadata:
    """The metadata every OMNIC variant shares."""
    metadata = Metadata()
    metadata["omnic.x_unit_code"] = header["x_units"]
    metadata["omnic.data_unit_code"] = header["data_units"]
    metadata["omnic.scan_points"] = header["scan_points"]
    metadata["omnic.zpd"] = header["zpd"]
    metadata["omnic.n_scans"] = header["n_scans"]
    metadata["omnic.n_background_scans"] = header["n_background_scans"]
    metadata["omnic.collection_length"] = header["collection_length"]
    metadata["omnic.reference_frequency"] = header["reference_frequency"]
    metadata["omnic.optical_velocity"] = header["optical_velocity"]

    x_unit, x_title = X_UNITS.get(header["x_units"], (None, "x axis"))
    y_unit, y_title = DATA_UNITS.get(header["data_units"], (None, "intensity"))
    metadata["x.unit"] = x_unit
    metadata["y.unit"] = y_unit
    metadata["omnic.data_kind"] = y_title
    metadata["omnic.x_kind"] = x_title
    return metadata


def _build_metadata(buffer: bytes, entries: list[dict], header: dict) -> Metadata:
    """Collect the file level metadata blocks."""
    metadata = Metadata()

    name = _read_text(buffer, NAME_OFFSET, NAME_LENGTH)
    if name:
        metadata["file.original_name"] = name

    if len(buffer) > TIMESTAMP_OFFSET + 4:
        stamp = struct.unpack_from("<I", buffer, TIMESTAMP_OFFSET)[0]
        if stamp:
            moment = datetime(1899, 12, 31, tzinfo=timezone.utc) + timedelta(seconds=int(stamp))
            metadata["acq.datetime"] = moment.isoformat()

    history = _read_text(buffer, header["position"] + HEADER_HISTORY, None)
    if history:
        metadata["omnic.history"] = history

    for entry in entries:
        if entry["key"] == KEY_USER_TEXT:
            text = _read_text(buffer, entry["offset"], entry["length"])
            if text:
                metadata["omnic.user_text"] = text
        elif entry["key"] == KEY_HISTORY:
            text = _read_text(buffer, entry["offset"], entry["length"])
            if text:
                metadata["omnic.history_block"] = text

    return metadata


def _build_dataset(
    x: np.ndarray,
    y: np.ndarray,
    z: Axis | None,
    metadata: Metadata,
    source_path: str | None,
    note: str,
) -> Dataset:
    """Finish the dataset: normalise the axis and attach the provenance."""
    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="thermo-omnic",
        producer="OMNIC",
        source_path=source_path,
        notes=(note,),
    )

    unit = metadata.get("x.unit")
    return Dataset(
        x=Axis(x, unit=unit if isinstance(unit, str) else None),
        y=y,
        z=z,
        metadata=metadata,
        provenance=provenance,
    )


def _read_text(buffer: bytes, offset: int, length: int | None) -> str:
    """Read a NUL terminated text field, or a fixed size one."""
    if offset >= len(buffer):
        return ""
    if length is None:
        end = buffer.find(b"\x00", offset)
        raw = buffer[offset:] if end == -1 else buffer[offset:end]
    else:
        raw = buffer[offset : offset + length]
    return _decode(raw)


def _decode(raw: bytes) -> str:
    """Decode a text field, cutting at the first NUL."""
    if b"\x00" in raw:
        raw = raw.split(b"\x00")[0]
    return raw.decode("utf-8", errors="replace").strip()


def _float_at(buffer: bytes, position: int, offset: int) -> float:
    """Read one float32 at an absolute offset, or 0.0 when out of range."""
    if position + offset + 4 > len(buffer):
        return 0.0
    return struct.unpack_from("<f", buffer, position + offset)[0]
