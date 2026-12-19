"""Read Thermo Fisher GRAMS / Galactic SPC files."""

from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    DIRECTORY_ENTRY_SIZE,
    EXPERIMENTS,
    FEXP_IEEE,
    HEADER_SIZE,
    LOG_HEADER_SIZE,
    MAX_POINTS,
    OLD_FIRST_SUBHEADER_OFFSET,
    OLD_HEADER_SIZE,
    POSTING,
    SUBHEADER_SIZE,
    TMULTI,
    TORDRD,
    TRANDM,
    TXVALS,
    TXYXYS,
    VERSION_NEW_BIG_ENDIAN,
    VERSION_NEW_LITTLE_ENDIAN,
    VERSION_OLD,
    X_UNITS,
    Y_UNITS,
    ZIP_SIGNATURES,
    bytes_per_value,
    decode_date,
    effective_exponent,
)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is a plausible SPC header.

    The format identifies itself with a single version byte at offset 1, which
    is far too weak on its own: the ZIP local header ``PK\\x03\\x04`` carries
    ``K`` = 0x4B in the very same position, so a bare version byte would let
    every ZIP archive (BRML, RASX, .ProcSpec, ...) claim this format. The
    container is therefore excluded explicitly, and the header length plus the
    point count and axis fields have to agree before the format is claimed.
    """
    if len(head) < OLD_HEADER_SIZE:
        return False
    if head[:4] in ZIP_SIGNATURES:
        return False
    version = head[1]
    if version == VERSION_OLD:
        return _old_header_is_plausible(head)
    if version not in (VERSION_NEW_LITTLE_ENDIAN, VERSION_NEW_BIG_ENDIAN):
        return False
    if len(head) < HEADER_SIZE:
        return False
    endian = ">" if version == VERSION_NEW_BIG_ENDIAN else "<"
    return _new_header_is_plausible(head, endian)


def _new_header_is_plausible(head: bytes, endian: str) -> bool:
    """Check the fields of a 512 byte header without decoding the data."""
    n_points = struct.unpack_from(endian + "I", head, 4)[0]
    if not 0 < n_points <= MAX_POINTS:
        return False
    first = struct.unpack_from(endian + "d", head, 8)[0]
    last = struct.unpack_from(endian + "d", head, 16)[0]
    return math.isfinite(first) and math.isfinite(last)


def _old_header_is_plausible(head: bytes) -> bool:
    """Check the fields of a 256 byte old-format header.

    ``0x4D`` is ``M``, a common byte in binary and text files alike, so the
    version byte is only accepted when the point count is a whole number and
    the X/Y unit codes exist in the defined tables.
    """
    n_points, first, last = struct.unpack_from("<3f", head, 4)
    if not (math.isfinite(n_points) and math.isfinite(first) and math.isfinite(last)):
        return False
    if not 1.0 <= n_points <= MAX_POINTS or n_points != int(n_points):
        return False
    return head[16] in X_UNITS and head[17] in Y_UNITS


def read_spc(path: Path | str) -> Dataset:
    """Read an SPC file into a Dataset."""
    path = Path(path)
    buffer = path.read_bytes()
    if len(buffer) < 3:
        raise FormatError("file is too short to be an SPC file", format_name="thermo-grams")
    if buffer[:4] in ZIP_SIGNATURES:
        raise FormatError(
            "the file is a ZIP archive, not a Thermo / Galactic SPC spectrum; "
            "read it with the plugin of the ZIP based format it holds",
            format_name="thermo-grams",
        )
    version = buffer[1]
    if version == VERSION_OLD:
        return _read_old_format(buffer, source_path=str(path))
    if version not in (VERSION_NEW_LITTLE_ENDIAN, VERSION_NEW_BIG_ENDIAN):
        raise FormatError(
            "Unrecognized file format: byte 01 must be either 4B, 4C or 4D",
            format_name="thermo-grams",
        )
    endian = ">" if version == VERSION_NEW_BIG_ENDIAN else "<"
    return _read_new_format(buffer, endian, source_path=str(path))


def _read_new_format(buffer: bytes, endian: str, source_path: str | None) -> Dataset:
    """Parse the 512 byte header and the sub-files that follow it."""
    if len(buffer) < HEADER_SIZE:
        raise FormatError(
            "file shorter than the 512 byte SPC header",
            format_name="thermo-grams",
        )

    header = _parse_new_header(buffer, endian)
    flags = header["ftflgs"]

    n_subfiles = header["fnsub"] if flags & TMULTI else 1
    if n_subfiles == 0:
        n_subfiles = 1

    xyxy = bool(flags & TXYXYS) and bool(flags & TXVALS)
    n_points = header["fnpts"]

    offsets = _subfile_offsets(buffer, header, n_subfiles, xyxy, endian)

    common_x: np.ndarray | None = None
    if flags & TXVALS and not xyxy and n_points > 0:
        common_x = _read_floats(buffer, HEADER_SIZE, n_points, endian)
    elif not xyxy and n_points > 0:
        common_x = _uniform_axis(header["ffirst"], header["flast"], n_points)

    spectra: list[np.ndarray] = []
    x_axes: list[np.ndarray] = []
    sub_times: list[float] = []
    sub_next: list[float] = []
    sub_wlevel: list[float] = []
    sub_headers: list[dict] = []

    for offset in offsets:
        sub = _parse_subheader(buffer, offset, endian)
        sub_headers.append(sub)
        exponent = effective_exponent(sub["subexp"], header["fexp"], flags)
        if xyxy:
            count = sub["subnpts"] or n_points
            x = _read_floats(buffer, offset + SUBHEADER_SIZE, count, endian)
            y = _read_values(
                buffer, offset + SUBHEADER_SIZE + 4 * count, count, exponent, flags, endian
            )
            x_axes.append(x)
        else:
            count = n_points
            y = _read_values(buffer, offset + SUBHEADER_SIZE, count, exponent, flags, endian)
        spectra.append(y)
        sub_times.append(sub["subtime"])
        sub_next.append(sub["subnext"])
        sub_wlevel.append(sub["subwlevel"])

    if not spectra:
        raise FormatError("no sub-files found", format_name="thermo-grams")

    if common_x is None and x_axes:
        common_x = x_axes[0]

    metadata = _build_metadata(header, sub_headers, buffer, endian)
    z_axis = _build_z_axis(header, flags, sub_times, sub_next, sub_wlevel, n_subfiles)

    if len(spectra) == 1:
        y = spectra[0]
        x = common_x if common_x is not None else np.arange(y.size, dtype=np.float64)
    else:
        lengths = {spectrum.size for spectrum in spectra}
        if len(lengths) != 1:
            metadata["spc.subfile_lengths"] = sorted(lengths)
            spectra = spectra[:1]
            z_axis = None
        x = common_x if common_x is not None else np.arange(spectra[0].size, dtype=np.float64)
        y = np.column_stack(spectra)

    x, y, reversed_axis = _normalize_axis(x, y)
    if reversed_axis:
        metadata["x.reversed"] = True

    x_unit = X_UNITS.get(header["fxtype"], str(header["fxtype"]))
    y_unit = Y_UNITS.get(header["fytype"], str(header["fytype"]))
    metadata["x.unit"] = x_unit
    metadata["y.unit"] = y_unit

    provenance = Provenance(
        format_name="thermo-grams",
        producer=EXPERIMENTS.get(header["fexper"]),
        source_path=source_path,
        notes=(f"SPC version 0x{buffer[1]:02X}",),
    )

    return Dataset(
        x=Axis(x, unit=x_unit, label=header["x_label"]),
        y=y,
        z=z_axis,
        metadata=metadata,
        provenance=provenance,
    )


def _read_old_format(buffer: bytes, source_path: str | None) -> Dataset:
    """Parse the 256 byte old (0x4D) header."""
    if len(buffer) < OLD_HEADER_SIZE:
        raise FormatError(
            "file shorter than the 256 byte old-format header",
            format_name="thermo-grams",
        )
    flags = buffer[0]
    exponent = struct.unpack_from("<b", buffer, 2)[0]
    n_points = int(struct.unpack_from("<f", buffer, 4)[0])
    first = float(struct.unpack_from("<f", buffer, 8)[0])
    last = float(struct.unpack_from("<f", buffer, 12)[0])
    x_type = buffer[16]
    y_type = buffer[17]

    width = bytes_per_value(exponent, flags)
    if flags & TMULTI and n_points:
        available = len(buffer) - OLD_FIRST_SUBHEADER_OFFSET - SUBHEADER_SIZE
        per_subfile = SUBHEADER_SIZE + width * n_points
        n_subfiles = max(1, available // per_subfile) if per_subfile else 1
    else:
        n_subfiles = 1

    spectra: list[np.ndarray] = []
    offset = OLD_FIRST_SUBHEADER_OFFSET
    for _ in range(n_subfiles):
        sub = _parse_subheader(buffer, offset, "<")
        sub_exponent = effective_exponent(sub["subexp"], exponent, flags)
        y = _read_values(
            buffer,
            offset + SUBHEADER_SIZE,
            n_points,
            sub_exponent,
            flags,
            "<",
            old_format=True,
        )
        spectra.append(y)
        offset += SUBHEADER_SIZE + width * n_points

    x = _uniform_axis(first, last, n_points)
    if len(spectra) == 1:
        y = spectra[0]
    else:
        y = np.column_stack(spectra)
    x, y, reversed_axis = _normalize_axis(x, y)

    metadata = Metadata()
    metadata["x.unit"] = X_UNITS.get(x_type, str(x_type))
    metadata["y.unit"] = Y_UNITS.get(y_type, str(y_type))
    metadata["spc.format"] = "old (0x4D)"
    if reversed_axis:
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="thermo-grams",
        source_path=source_path,
        notes=("SPC old format 0x4D",),
    )
    return Dataset(
        x=Axis(x, unit=metadata["x.unit"]),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _parse_new_header(buffer: bytes, endian: str) -> dict:
    """Decode the 512 byte header of the new format."""
    header: dict = {}
    header["ftflgs"] = buffer[0]
    header["fversn"] = buffer[1]
    header["fexper"] = buffer[2]
    header["fexp"] = struct.unpack_from(endian + "b", buffer, 3)[0]
    header["fnpts"] = struct.unpack_from(endian + "I", buffer, 4)[0]
    header["ffirst"] = struct.unpack_from(endian + "d", buffer, 8)[0]
    header["flast"] = struct.unpack_from(endian + "d", buffer, 16)[0]
    header["fnsub"] = struct.unpack_from(endian + "I", buffer, 24)[0]
    header["fxtype"] = buffer[28]
    header["fytype"] = buffer[29]
    header["fztype"] = buffer[30]
    header["fpost"] = buffer[31]
    header["fdate"] = struct.unpack_from(endian + "I", buffer, 32)[0]
    header["fres"] = _decode_text(buffer[36:45])
    header["fsource"] = _decode_text(buffer[45:54])
    header["fpeakpt"] = struct.unpack_from(endian + "H", buffer, 54)[0]
    header["fspare"] = list(struct.unpack_from(endian + "8f", buffer, 56))
    header["fcmnt"] = _decode_text(buffer[88:218])
    labels = _split_labels(buffer[218:248])
    header["x_label"] = labels[0] or None
    header["y_label"] = labels[1] or None
    header["z_label"] = labels[2] or None
    header["flogoff"] = struct.unpack_from(endian + "I", buffer, 248)[0]
    header["fmods"] = struct.unpack_from(endian + "I", buffer, 252)[0]
    header["fprocs"] = buffer[256]
    header["flevel"] = buffer[257]
    header["fsampin"] = struct.unpack_from(endian + "H", buffer, 258)[0]
    header["ffactor"] = struct.unpack_from(endian + "f", buffer, 260)[0]
    header["fmethod"] = _decode_text(buffer[264:312])
    header["fzinc"] = struct.unpack_from(endian + "f", buffer, 312)[0]
    header["fwplanes"] = struct.unpack_from(endian + "I", buffer, 316)[0]
    header["fwinc"] = struct.unpack_from(endian + "f", buffer, 320)[0]
    header["fwtype"] = buffer[324]
    return header


def _parse_subheader(buffer: bytes, offset: int, endian: str) -> dict:
    """Decode one 32 byte sub-header."""
    if offset + SUBHEADER_SIZE > len(buffer):
        raise FormatError(
            "sub-header runs past the end of the file",
            offset=offset,
            format_name="thermo-grams",
        )
    return {
        "subflgs": buffer[offset],
        "subexp": struct.unpack_from(endian + "b", buffer, offset + 1)[0],
        "subindx": struct.unpack_from(endian + "H", buffer, offset + 2)[0],
        "subtime": struct.unpack_from(endian + "f", buffer, offset + 4)[0],
        "subnext": struct.unpack_from(endian + "f", buffer, offset + 8)[0],
        "subnois": struct.unpack_from(endian + "f", buffer, offset + 12)[0],
        "subnpts": struct.unpack_from(endian + "I", buffer, offset + 16)[0],
        "subscan": struct.unpack_from(endian + "I", buffer, offset + 20)[0],
        "subwlevel": struct.unpack_from(endian + "f", buffer, offset + 24)[0],
    }


def _subfile_offsets(
    buffer: bytes,
    header: dict,
    n_subfiles: int,
    xyxy: bool,
    endian: str,
) -> list[int]:
    """Locate the sub-files, through the directory when the file has one."""
    if xyxy and header["fnpts"]:
        directory_offset = header["fnpts"]
        fits = (
            directory_offset >= HEADER_SIZE
            and directory_offset + DIRECTORY_ENTRY_SIZE * n_subfiles <= len(buffer)
        )
        if fits:
            offsets: list[int] = []
            for index in range(n_subfiles):
                position = directory_offset + DIRECTORY_ENTRY_SIZE * index
                start = struct.unpack_from(endian + "I", buffer, position)[0]
                if start < HEADER_SIZE or start + SUBHEADER_SIZE > len(buffer):
                    return []
                offsets.append(start)
            return offsets

    offsets = []
    position = HEADER_SIZE
    exponent = effective_exponent(0, header["fexp"], header["ftflgs"])
    width = bytes_per_value(exponent, header["ftflgs"])
    count = header["fnpts"]
    for _ in range(n_subfiles):
        if position + SUBHEADER_SIZE > len(buffer):
            break
        offsets.append(position)
        position += SUBHEADER_SIZE + width * count
    return offsets


def _read_floats(buffer: bytes, offset: int, count: int, endian: str) -> np.ndarray:
    """Read count float32 values."""
    if count <= 0:
        return np.zeros(0, dtype=np.float64)
    if offset + 4 * count > len(buffer):
        raise FormatError(
            "float array runs past the end of the file",
            offset=offset,
            format_name="thermo-grams",
        )
    return np.frombuffer(buffer, dtype=endian + "f4", count=count).astype(np.float64)


def _read_values(
    buffer: bytes,
    offset: int,
    count: int,
    exponent: int,
    flags: int,
    endian: str,
    old_format: bool = False,
) -> np.ndarray:
    """Decode the Y values of one sub-file."""
    if count <= 0:
        return np.zeros(0, dtype=np.float64)
    width = bytes_per_value(exponent, flags)
    if offset + width * count > len(buffer):
        raise FormatError(
            "Y values run past the end of the file",
            offset=offset,
            format_name="thermo-grams",
        )
    raw = buffer[offset : offset + width * count]
    if exponent == FEXP_IEEE:
        return np.frombuffer(raw, dtype=endian + "f4", count=count).astype(np.float64)
    if width == 2:
        values = np.frombuffer(raw, dtype=endian + "i2", count=count).astype(np.float64)
        return values * (2.0 ** (exponent - 16))
    if old_format:
        return _old_int32(raw, count) * (2.0 ** (exponent - 32))
    values = np.frombuffer(raw, dtype=endian + "i4", count=count).astype(np.float64)
    return values * (2.0 ** (exponent - 32))


def _old_int32(raw: bytes, count: int) -> np.ndarray:
    """Old format 32 bit values store the most significant word first."""
    values = np.empty(count, dtype=np.float64)
    for index in range(count):
        chunk = raw[4 * index : 4 * index + 4]
        low = int.from_bytes(chunk[0:2], "little", signed=True)
        high = int.from_bytes(chunk[2:4], "little", signed=True)
        values[index] = (high << 16) | low
    return values


def _uniform_axis(first: float, last: float, count: int) -> np.ndarray:
    """Build the evenly spaced X axis described by the header."""
    if count <= 0:
        return np.zeros(0, dtype=np.float64)
    if count == 1:
        return np.array([first], dtype=np.float64)
    axis = first + (last - first) * (np.arange(count, dtype=np.float64) / (count - 1))
    axis[-1] = last
    return axis


def _normalize_axis(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, bool]:
    """Make the X axis ascending, reversing the data with it when needed."""
    if x.size < 2:
        return x, y, False
    if x[0] > x[-1]:
        return x[::-1].copy(), y[..., ::-1].copy(), True
    return x, y, False


def _build_z_axis(
    header: dict,
    flags: int,
    sub_times: list[float],
    sub_next: list[float],
    sub_wlevel: list[float],
    n_subfiles: int,
) -> Axis | None:
    """Derive the Z coordinates of the sub-files."""
    if n_subfiles < 2 or not flags & TMULTI:
        return None

    if flags & (TORDRD | TRANDM):
        values = np.asarray(sub_times, dtype=np.float64)
    else:
        increment = header["fzinc"]
        if not increment and sub_next and sub_times:
            increment = sub_next[0] - sub_times[0]
        if not increment:
            values = np.asarray(sub_times, dtype=np.float64)
        else:
            values = sub_times[0] + increment * np.arange(len(sub_times), dtype=np.float64)

    unit = X_UNITS.get(header["fztype"], str(header["fztype"]))
    return Axis(values, unit=unit, label="z")


def _build_metadata(header: dict, sub_headers: list[dict], buffer: bytes, endian: str) -> Metadata:
    """Collect everything we know about the file into the metadata store."""
    metadata = Metadata()
    metadata["spc.version_byte"] = header["fversn"]
    metadata["spc.flags"] = header["ftflgs"]
    metadata["spc.experiment"] = EXPERIMENTS.get(header["fexper"], str(header["fexper"]))
    metadata["spc.posting"] = POSTING.get(header["fpost"], str(header["fpost"]))
    metadata["spc.n_points"] = header["fnpts"]
    metadata["spc.n_subfiles"] = header["fnsub"]
    metadata["spc.exponent"] = header["fexp"]
    if header["fcmnt"]:
        metadata["sample.comment"] = header["fcmnt"]
    if header["fmethod"]:
        metadata["acq.method"] = header["fmethod"]
    if header["fsource"]:
        metadata["acq.source"] = header["fsource"]
    if header["fres"]:
        metadata["acq.resolution"] = header["fres"]
    if header["x_label"]:
        metadata["x.label"] = header["x_label"]
    if header["y_label"]:
        metadata["y.label"] = header["y_label"]
    if header["z_label"]:
        metadata["z.label"] = header["z_label"]
    date = decode_date(header["fdate"])
    if date:
        metadata["acq.datetime"] = date
    if header["fwplanes"]:
        metadata["spc.w_planes"] = header["fwplanes"]

    log = _read_log(buffer, header["flogoff"], endian)
    if log:
        metadata["spc.log"] = log

    if sub_headers:
        metadata["spc.subfile_scans"] = [sub["subscan"] for sub in sub_headers]
    return metadata


def _read_log(buffer: bytes, log_offset: int, endian: str) -> str:
    """Read the log block, if the file has one."""
    if not log_offset or log_offset + LOG_HEADER_SIZE > len(buffer):
        return ""
    size_disk, _size_memory, text_offset, _binary_size, _disk_size = struct.unpack_from(
        endian + "5I", buffer, log_offset
    )
    start = log_offset + text_offset
    end = log_offset + size_disk
    if start >= len(buffer):
        return ""
    text = buffer[start : min(end, len(buffer))]
    return text.split(b"\x00")[0].decode("utf-8", errors="replace").strip()


def _split_labels(raw: bytes) -> list[str]:
    """The axis label field holds up to three NUL separated labels (X, Y, Z)."""
    parts = raw.split(b"\x00")
    labels = []
    for index in range(3):
        chunk = parts[index] if index < len(parts) else b""
        labels.append(_decode_text(chunk))
    return labels


def _decode_text(raw: bytes) -> str:
    """Decode a NUL terminated single byte text field."""
    if b"\x00" in raw:
        raw = raw.split(b"\x00")[0]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("windows-1252", errors="replace")
    return text.strip()
