"""Read Renishaw WiRE .wdf files."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    BLOCK_DATA,
    BLOCK_HEADER_SIZE,
    BLOCK_MAP,
    BLOCK_ORIGIN,
    BLOCK_XLIST,
    BLOCK_YLIST,
    HEADER_ACCUMULATION_COUNT,
    HEADER_APPLICATION_NAME,
    HEADER_APPLICATION_NAME_END,
    HEADER_APPLICATION_VERSION,
    HEADER_CAPACITY,
    HEADER_COUNT,
    HEADER_LASER_WAVENUMBER,
    HEADER_MEASUREMENT_TYPE,
    HEADER_OTHER_DATA_COUNT,
    HEADER_POINT_COUNT,
    HEADER_SCAN_TYPE,
    HEADER_SIZE,
    HEADER_SPECTRAL_UNIT,
    HEADER_TITLE,
    HEADER_TITLE_END,
    HEADER_USERNAME,
    HEADER_USERNAME_END,
    HEADER_X_SIZE,
    HEADER_Y_SIZE,
    MAGIC,
    MEASUREMENT_TYPES,
    X_UNIT_LABELS,
)


def read_wdf(path: Path | str) -> Dataset:
    """Read a .wdf file into a Dataset."""
    path = Path(path)
    buffer = path.read_bytes()
    if buffer[:4] != MAGIC:
        raise FormatError(
            "not a Renishaw .wdf file: expected the WDF1 magic",
            format_name="renishaw-wdf",
        )
    if len(buffer) < HEADER_SIZE:
        raise FormatError(
            "the .wdf file is shorter than its 512 byte header",
            format_name="renishaw-wdf",
        )

    header = _parse_header(buffer)
    blocks = _parse_blocks(buffer)

    data_block = _find(blocks, BLOCK_DATA)
    xlist_block = _find(blocks, BLOCK_XLIST)
    if data_block is None or xlist_block is None:
        raise FormatError(
            "the .wdf file has no DATA or XLST block",
            format_name="renishaw-wdf",
        )

    point_count = header["point_count"]
    spectrum_count = header["count"]
    if point_count == 0 or spectrum_count == 0:
        raise FormatError(
            "the .wdf file has no spectra",
            format_name="renishaw-wdf",
        )

    x_data_type, x_unit_code = struct.unpack_from("<2I", buffer, xlist_block["payload_offset"])
    axis = _f32_values(buffer, xlist_block["payload_offset"] + 8, point_count)

    available = data_block["payload_len"] // (4 * point_count)
    if available < spectrum_count:
        raise FormatError(
            f"the DATA block holds {available} spectra but the header says {spectrum_count}",
            format_name="renishaw-wdf",
        )

    spectra = [
        _f32_values(
            buffer,
            data_block["payload_offset"] + index * point_count * 4,
            point_count,
        )
        for index in range(spectrum_count)
    ]

    y = spectra[0] if len(spectra) == 1 else np.column_stack(spectra)

    metadata = _build_metadata(buffer, blocks, header)
    metadata["wdf.x_data_type"] = x_data_type
    metadata["wdf.x_unit_code"] = x_unit_code
    metadata["wdf.block_names"] = [block["name"] for block in blocks]

    ylist = _find(blocks, BLOCK_YLIST)
    if ylist is not None and ylist["payload_len"] >= 8:
        y_data_type, y_unit_code = struct.unpack_from("<2I", buffer, ylist["payload_offset"])
        metadata["wdf.y_data_type"] = y_data_type
        metadata["wdf.y_unit_code"] = y_unit_code
        metadata["y.unit"] = X_UNIT_LABELS.get(y_unit_code, str(y_unit_code))

    unit = X_UNIT_LABELS.get(x_unit_code, f"wdf-unit-{x_unit_code}")
    metadata["x.unit"] = unit

    if axis.size > 1 and axis[0] > axis[-1]:
        axis = axis[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    z_axis = None
    if spectrum_count > 1:
        z_axis = Axis(np.arange(spectrum_count, dtype=np.float64), unit=None, label="spectrum")

    provenance = Provenance(
        format_name="renishaw-wdf",
        producer="Renishaw WiRE",
        source_path=str(path),
        notes=("Renishaw WDF container",),
    )

    return Dataset(
        x=Axis(axis, unit=unit),
        y=y,
        z=z_axis,
        metadata=metadata,
        provenance=provenance,
    )


def _parse_header(buffer: bytes) -> dict:
    """Decode the fixed 512 byte file header."""
    version = ".".join(
        str(struct.unpack_from("<H", buffer, HEADER_APPLICATION_VERSION + index * 2)[0])
        for index in range(4)
    )
    return {
        "point_count": struct.unpack_from("<I", buffer, HEADER_POINT_COUNT)[0],
        "capacity": struct.unpack_from("<Q", buffer, HEADER_CAPACITY)[0],
        "count": struct.unpack_from("<Q", buffer, HEADER_COUNT)[0],
        "accumulation_count": struct.unpack_from("<I", buffer, HEADER_ACCUMULATION_COUNT)[0],
        "y_size": struct.unpack_from("<I", buffer, HEADER_Y_SIZE)[0],
        "x_size": struct.unpack_from("<I", buffer, HEADER_X_SIZE)[0],
        "other_data_count": struct.unpack_from("<I", buffer, HEADER_OTHER_DATA_COUNT)[0],
        "application_name": _text(buffer, HEADER_APPLICATION_NAME, HEADER_APPLICATION_NAME_END),
        "application_version": version,
        "scan_type": struct.unpack_from("<I", buffer, HEADER_SCAN_TYPE)[0],
        "measurement_type": struct.unpack_from("<I", buffer, HEADER_MEASUREMENT_TYPE)[0],
        "spectral_unit": struct.unpack_from("<I", buffer, HEADER_SPECTRAL_UNIT)[0],
        "laser_wavenumber": struct.unpack_from("<f", buffer, HEADER_LASER_WAVENUMBER)[0],
        "username": _text(buffer, HEADER_USERNAME, HEADER_USERNAME_END),
        "title": _text(buffer, HEADER_TITLE, HEADER_TITLE_END),
    }


def _parse_blocks(buffer: bytes) -> list[dict]:
    """Walk the chain of blocks that follows the file header."""
    blocks: list[dict] = []
    offset = 0
    while offset + BLOCK_HEADER_SIZE <= len(buffer):
        name = buffer[offset : offset + 4].decode("latin-1", errors="replace")
        size = struct.unpack_from("<Q", buffer, offset + 8)[0]
        if size < BLOCK_HEADER_SIZE:
            raise FormatError(
                f"the block {name} at {offset} is shorter than its header",
                offset=offset,
                format_name="renishaw-wdf",
            )
        if offset + size > len(buffer):
            raise FormatError(
                f"the block {name} at {offset} runs past the end of the file",
                offset=offset,
                format_name="renishaw-wdf",
            )
        blocks.append(
            {
                "name": name,
                "uid": struct.unpack_from("<I", buffer, offset + 4)[0],
                "payload_offset": offset + BLOCK_HEADER_SIZE,
                "payload_len": size - BLOCK_HEADER_SIZE,
            }
        )
        offset += size
    return blocks


def _find(blocks: list[dict], name: str) -> dict | None:
    """The first block with the given name."""
    for block in blocks:
        if block["name"] == name:
            return block
    return None


def _f32_values(buffer: bytes, offset: int, count: int) -> np.ndarray:
    """Read count float32 values."""
    if count <= 0:
        return np.zeros(0, dtype=np.float64)
    if offset + 4 * count > len(buffer):
        raise FormatError(
            "a float array runs past the end of the file",
            offset=offset,
            format_name="renishaw-wdf",
        )
    return np.frombuffer(buffer, dtype="<f4", count=count, offset=offset).astype(np.float64)


def _build_metadata(buffer: bytes, blocks: list[dict], header: dict) -> Metadata:
    """Collect the container metadata."""
    metadata = Metadata()
    metadata["wdf.point_count"] = header["point_count"]
    metadata["wdf.capacity"] = header["capacity"]
    metadata["wdf.spectrum_count"] = header["count"]
    metadata["wdf.accumulation_count"] = header["accumulation_count"]
    metadata["wdf.x_size"] = header["x_size"]
    metadata["wdf.y_size"] = header["y_size"]
    metadata["wdf.other_data_count"] = header["other_data_count"]
    metadata["wdf.scan_type"] = header["scan_type"]
    metadata["wdf.measurement_type"] = header["measurement_type"]
    metadata["wdf.measurement_type_label"] = MEASUREMENT_TYPES.get(
        header["measurement_type"], "unknown"
    )
    metadata["wdf.spectral_unit_code"] = header["spectral_unit"]
    metadata["wdf.laser_wavenumber"] = header["laser_wavenumber"]
    if header["application_name"]:
        metadata["acq.application"] = header["application_name"]
    if header["application_version"]:
        metadata["acq.application_version"] = header["application_version"]
    if header["username"]:
        metadata["acq.username"] = header["username"]
    if header["title"]:
        metadata["title"] = header["title"]
    if _find(blocks, BLOCK_ORIGIN) is not None:
        metadata["wdf.has_navigation"] = True
    if _find(blocks, BLOCK_MAP) is not None:
        metadata["wdf.has_map"] = True
    return metadata


def _text(buffer: bytes, start: int, end: int) -> str:
    """Read a NUL terminated ASCII field."""
    raw = buffer[start:end].split(b"\x00")[0]
    return raw.decode("latin-1", errors="replace").strip()
