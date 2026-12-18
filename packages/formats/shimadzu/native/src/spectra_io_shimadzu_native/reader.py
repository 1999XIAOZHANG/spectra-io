"""Read Shimadzu UVProbe native ``.spc`` spectra.

The extension is shared with Thermo / Galactic SPC and with other vendors, so
the reader dispatches on content: an OLE2 compound document is decoded through
:class:`spectra_io.ole.CompoundFile`, and the instrument "flat" record through
its fixed 0x78 byte header.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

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
from spectra_io.ole import CompoundFile
from spectra_io.probe import OLE2_SIGNATURE

from .constants import (
    DEFAULT_X_UNIT,
    EXTENSIONS,
    FLAT_DATE_BYTES,
    FLAT_FIXED_WORD,
    FLAT_HEADER_BYTES,
    FLAT_MODES,
    FLAT_OFFSET_DATE,
    FLAT_OFFSET_FAMILY,
    FLAT_OFFSET_FIXED,
    FLAT_OFFSET_INTERVAL_CODE,
    FLAT_OFFSET_MODE,
    FLAT_OFFSET_ORDINATE_MAX,
    FLAT_OFFSET_ORDINATE_MIN,
    FLAT_OFFSET_POINTS,
    FLAT_OFFSET_SPEED,
    FLAT_OFFSET_TIME,
    FLAT_OFFSET_VALUES,
    FLAT_OFFSET_X_HIGH,
    FLAT_OFFSET_X_LOW,
    FLAT_SPEED_CODES,
    FLAT_TIME_BYTES,
    GALACTIC_VERSION_BYTES,
    GALACTIC_VERSION_OFFSET,
    HEADER_MODE_OFFSET,
    HEADER_POINT_OFFSET,
    OLE2_MODES,
    STORAGE_PATTERN,
    STREAM_HEADER,
    STREAM_HEADER_INFO,
    STREAM_X,
    STREAM_Y,
)


def read_shimadzu_spectrum(path: Path | str) -> Dataset:
    """Read a Shimadzu native ``.spc`` spectrum into a Dataset."""
    path = Path(path)
    data = path.read_bytes()
    if data[: len(OLE2_SIGNATURE)] == OLE2_SIGNATURE:
        return _read_ole(path, data)
    return _read_flat(path, data)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is a Shimadzu native spectrum.

    The OLE2 branch needs the ``.spc`` suffix, because the container alone is
    shared with every other compound document. The flat branch validates the
    fixed header fields and rejects the Galactic SPC version byte, which lives
    at offset 1 of a different format.
    """
    if suffix.lower() not in EXTENSIONS:
        return False
    if head[: len(OLE2_SIGNATURE)] == OLE2_SIGNATURE:
        return True
    if len(head) < FLAT_HEADER_BYTES:
        return False
    if head[GALACTIC_VERSION_OFFSET] in GALACTIC_VERSION_BYTES:
        return False
    if struct.unpack_from("<H", head, FLAT_OFFSET_FIXED)[0] != FLAT_FIXED_WORD:
        return False
    mode = struct.unpack_from("<H", head, FLAT_OFFSET_MODE)[0]
    if mode not in (1, 2, 3):
        return False
    if struct.unpack_from("<H", head, FLAT_OFFSET_SPEED)[0] not in FLAT_SPEED_CODES:
        return False
    high = struct.unpack_from("<f", head, FLAT_OFFSET_X_HIGH)[0]
    low = struct.unpack_from("<f", head, FLAT_OFFSET_X_LOW)[0]
    points = struct.unpack_from("<H", head, FLAT_OFFSET_POINTS)[0]
    return bool(
        np.isfinite(high)
        and np.isfinite(low)
        and 0.0 < low < high < 100_000.0
        and 1 <= points <= 1_000_000
    )


def _read_flat(path: Path, data: bytes) -> Dataset:
    """Decode the instrument flat record."""
    if len(data) < FLAT_HEADER_BYTES:
        raise FormatError(
            f"the flat Shimadzu record is shorter than its {FLAT_HEADER_BYTES} byte header",
            offset=len(data),
            format_name="shimadzu-native",
        )
    points = struct.unpack_from("<H", data, FLAT_OFFSET_POINTS)[0]
    expected = FLAT_OFFSET_VALUES + 4 * points
    if points == 0:
        raise FormatError(
            "the flat Shimadzu header declares zero points",
            offset=FLAT_OFFSET_POINTS,
            format_name="shimadzu-native",
        )
    if len(data) < expected:
        raise FormatError(
            f"the flat Shimadzu record needs {expected} bytes, the file holds {len(data)}",
            offset=len(data),
            format_name="shimadzu-native",
        )
    high = struct.unpack_from("<f", data, FLAT_OFFSET_X_HIGH)[0]
    low = struct.unpack_from("<f", data, FLAT_OFFSET_X_LOW)[0]
    if not (np.isfinite(low) and np.isfinite(high) and low < high):
        raise FormatError(
            f"the flat Shimadzu wavelength range {low}..{high} is invalid",
            offset=FLAT_OFFSET_X_HIGH,
            format_name="shimadzu-native",
        )
    axis = np.linspace(float(low), float(high), points)
    values = np.frombuffer(data, dtype="<f4", count=points, offset=FLAT_OFFSET_VALUES).astype(
        np.float64
    )

    mode_code = struct.unpack_from("<H", data, FLAT_OFFSET_MODE)[0]
    metadata = Metadata()
    metadata["shimadzu.container"] = "flat"
    metadata["shimadzu.mode_code"] = mode_code
    metadata["shimadzu.interval_code"] = struct.unpack_from("<H", data, FLAT_OFFSET_INTERVAL_CODE)[
        0
    ]
    metadata["shimadzu.speed_code"] = struct.unpack_from("<H", data, FLAT_OFFSET_SPEED)[0]
    metadata["shimadzu.family_word"] = struct.unpack_from("<H", data, FLAT_OFFSET_FAMILY)[0]
    metadata["shimadzu.time"] = _text(data, FLAT_OFFSET_TIME, FLAT_TIME_BYTES)
    metadata["shimadzu.date"] = _text(data, FLAT_OFFSET_DATE, FLAT_DATE_BYTES)
    metadata["shimadzu.points"] = points
    metadata["shimadzu.ordinate_max"] = round(
        float(struct.unpack_from("<f", data, FLAT_OFFSET_ORDINATE_MAX)[0]), 6
    )
    metadata["shimadzu.ordinate_min"] = round(
        float(struct.unpack_from("<f", data, FLAT_OFFSET_ORDINATE_MIN)[0]), 6
    )
    metadata["x.unit"] = DEFAULT_X_UNIT
    name = FLAT_MODES.get(mode_code, "sample")
    if mode_code not in FLAT_MODES:
        metadata["shimadzu.unknown_mode"] = True
    else:
        metadata["y.unit"] = "AU"

    signal = Signal(
        values=values,
        dims=("x",),
        coords={"x": Axis(axis, unit=DEFAULT_X_UNIT, label="wavelength")},
        role=ROLE_SAMPLE,
        name=name,
    )
    return Dataset.from_signals(
        [signal],
        metadata=metadata,
        provenance=Provenance(
            format_name="shimadzu-native",
            producer="Shimadzu UVProbe",
            source_path=str(path),
            notes=(f"Shimadzu flat .spc record, signal {name}",),
        ),
    )


def _read_ole(path: Path, data: bytes) -> Dataset:
    """Decode the UVProbe OLE2 compound document."""
    document = CompoundFile(data, format_name="shimadzu-native")
    datasets: dict[tuple[int, int], dict[str, bytes]] = {}
    for full_path, payload in document.streams().items():
        location = _locate(full_path)
        if location is None:
            continue
        storage, dataset, leaf = location
        datasets.setdefault((storage, dataset), {})[leaf] = payload
    if not datasets:
        raise FormatError(
            "the .spc document holds no UVProbe data set",
            format_name="shimadzu-native",
        )

    spectra: list[np.ndarray] = []
    axes: list[np.ndarray] = []
    modes: list[int | None] = []
    names: list[str] = []
    for key in sorted(datasets):
        block = datasets[key]
        x = _doubles(block.get(STREAM_X))
        y = _doubles(block.get(STREAM_Y))
        if x.size == 0 or y.size == 0:
            continue
        header = block.get(STREAM_HEADER)
        declared = x.size
        mode = None
        if header is not None and len(header) >= HEADER_MODE_OFFSET + 4:
            declared = struct.unpack_from("<I", header, HEADER_POINT_OFFSET)[0] or x.size
            mode = struct.unpack_from("<I", header, HEADER_MODE_OFFSET)[0]
        count = min(x.size, y.size, declared)
        if count == 0:
            continue
        order = np.argsort(x[:count], kind="stable")
        axes.append(x[:count][order])
        spectra.append(y[:count][order])
        modes.append(mode)
        names.append(_dataset_name(block.get(STREAM_HEADER_INFO), key[1]))

    if not spectra:
        raise FormatError(
            "the .spc document holds no spectrum data",
            format_name="shimadzu-native",
        )
    shortest = min(array.size for array in spectra)
    axis = axes[0][:shortest]
    matrix = np.column_stack([array[:shortest] for array in spectra])
    y = matrix[:, 0] if matrix.shape[1] == 1 else matrix

    mode = modes[0]
    label = OLE2_MODES.get(mode if mode is not None else -1, "sample")
    metadata = Metadata()
    metadata["shimadzu.container"] = "ole2"
    metadata["shimadzu.datasets"] = len(spectra)
    metadata["shimadzu.dataset_names"] = names
    metadata["shimadzu.measuring_mode"] = label
    metadata["shimadzu.mode_words"] = modes
    metadata["shimadzu.points"] = shortest
    metadata["x.unit"] = DEFAULT_X_UNIT
    if mode is not None and mode in OLE2_MODES:
        metadata["y.unit"] = "AU" if label == "absorbance" else "%"
    else:
        metadata["shimadzu.unknown_mode"] = True

    return Dataset.from_arrays(
        axis,
        y,
        unit=DEFAULT_X_UNIT,
        label="wavelength",
        metadata=metadata,
        provenance=Provenance(
            format_name="shimadzu-native",
            producer="Shimadzu UVProbe",
            source_path=str(path),
            notes=(f"UVProbe OLE2 document, {len(spectra)} data sets",),
        ),
    )


def _locate(path: str) -> tuple[int, int, str] | None:
    """Storage number, data set number and leaf name of one stream path."""
    trimmed = path[:-1] if path.endswith("/") else path
    head, separator, leaf = trimmed.rpartition("/")
    if not separator:
        return None
    match = re.match(STORAGE_PATTERN, head + "/")
    if not match:
        return None
    return int(match.group(1)), int(match.group(2)), leaf


def _doubles(payload: bytes | None) -> np.ndarray:
    if not payload:
        return np.zeros(0, dtype=np.float64)
    return np.frombuffer(payload, dtype="<f8", count=len(payload) // 8).astype(np.float64)


def _dataset_name(payload: bytes | None, fallback: int) -> str:
    """The .NET string that names a data set, when the stream starts with one."""
    if not payload:
        return f"dataset_{fallback + 1}"
    text = _dotnet_string(payload)
    return text or f"dataset_{fallback + 1}"


def _dotnet_string(payload: bytes) -> str | None:
    """Decode the leading length-prefixed .NET string of a header stream."""
    if not payload:
        return None
    length = payload[0]
    offset = 1
    if length & 0x80:
        if len(payload) < 2:
            return None
        length = (length & 0x7F) | (payload[1] << 7)
        offset = 2
    if length == 0 or offset + length > len(payload):
        return None
    raw = payload[offset : offset + length]
    text = raw.decode("latin-1", errors="replace").strip()
    return text if text and text.isprintable() else None


def _text(data: bytes, offset: int, length: int) -> str:
    raw = data[offset : offset + length].split(b"\x00", 1)[0]
    return raw.decode("latin-1", errors="replace").strip()


__all__ = ["EXTENSIONS", "detect", "read_shimadzu_spectrum"]
