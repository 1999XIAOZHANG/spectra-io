"""Read MATLAB MAT v5/v7 and RData files."""

from __future__ import annotations

import gzip
import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    AXIS_NAMES,
    GZIP_SIGNATURE,
    HDF5_SIGNATURE,
    MAT_SIGNATURE,
    MI_COMPRESSED,
    MI_MATRIX,
    NUMERIC_CLASSES,
    R_CHARSXP,
    R_CPLXSXP,
    R_EXPRSXP,
    R_HAS_ATTR,
    R_HAS_TAG,
    R_INTSXP,
    R_LGLSXP,
    R_LISTSXP,
    R_NILVALUE,
    R_RAWSXP,
    R_REALSXP,
    R_REFSXP,
    R_STRSXP,
    R_SYMSXP,
    R_VECSXP,
    RDATA_SIGNATURES,
)
from .mat73 import read_mat_v73


def read_matlab(path: Path | str) -> Dataset:
    """Read a MAT v5/v7, MAT v7.3 or RData file into a Dataset."""
    path = Path(path)
    buffer = path.read_bytes()
    if buffer.startswith(HDF5_SIGNATURE):
        # MAT v7.3 is HDF5; identification stays here, parsing lives in mat73.
        return read_mat_v73(path)
    if buffer.startswith(GZIP_SIGNATURE) or buffer.startswith(RDATA_SIGNATURES):
        return _read_rdata(buffer, source_path=str(path))
    if not buffer.startswith(MAT_SIGNATURE):
        raise FormatError("the file is not a MATLAB v5/v7 MAT-file", format_name="matlab")
    return _read_mat(buffer, source_path=str(path))


def _read_mat(buffer: bytes, *, source_path: str) -> Dataset:
    if len(buffer) < 128:
        raise FormatError("MAT-file is shorter than its 128 byte header", format_name="matlab")
    indicator = buffer[126:128]
    if indicator == b"IM":
        endian = "<"
    elif indicator == b"MI":
        endian = ">"
    else:
        raise FormatError(
            f"unknown MAT endian indicator {indicator!r}",
            offset=126,
            format_name="matlab",
        )

    arrays = _parse_mat_elements(buffer, 128, endian)
    if not arrays:
        raise FormatError("MAT-file contains no numeric arrays", format_name="matlab")
    metadata = Metadata()
    metadata["mat.endian"] = "little" if endian == "<" else "big"
    metadata["mat.version"] = int.from_bytes(buffer[124:126], "little" if endian == "<" else "big")
    metadata["mat.variables"] = sorted(arrays)
    x, y, x_name, y_name, unit = _select_arrays(arrays, metadata)
    metadata["mat.x_variable"] = x_name
    metadata["mat.y_variable"] = y_name

    provenance = Provenance(
        format_name="matlab",
        producer="MATLAB",
        source_path=source_path,
        notes=("MAT v5/v7 numeric array",),
    )
    return Dataset(
        x=Axis(x, unit=unit, label=x_name),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _parse_mat_elements(buffer: bytes, start: int, endian: str) -> dict[str, np.ndarray]:
    arrays: dict[str, np.ndarray] = {}
    position = start
    fallback = 0
    while position + 8 <= len(buffer):
        data_type, size, data, position = _read_mat_element(buffer, position, endian)
        if data_type == 0:
            break
        if data_type == MI_COMPRESSED:
            try:
                inner = zlib.decompress(data)
            except zlib.error as exc:
                raise FormatError(
                    "invalid compressed MAT element",
                    offset=position,
                    format_name="matlab",
                ) from exc
            arrays.update(_parse_mat_elements(inner, 0, endian))
            continue
        if data_type != MI_MATRIX:
            continue
        name, values = _parse_mat_matrix(data, endian)
        if values is None:
            continue
        if not name:
            name = f"var{fallback}"
            fallback += 1
        arrays[name] = values
    return arrays


def _read_mat_element(buffer: bytes, position: int, endian: str) -> tuple[int, int, bytes, int]:
    if position + 8 > len(buffer):
        raise FormatError("truncated MAT element tag", offset=position, format_name="matlab")
    order = "little" if endian == "<" else "big"
    first = int.from_bytes(buffer[position : position + 4], order)
    if first >> 16:
        # Small data element: type in the low 16 bits, size in the high 16.
        data_type = first & 0xFFFF
        size = first >> 16
        data = buffer[position + 4 : position + 4 + size]
        return data_type, size, data, position + 8

    data_type = first
    size = int.from_bytes(buffer[position + 4 : position + 8], "little" if endian == "<" else "big")
    if size < 0 or position + 8 + size > len(buffer):
        raise FormatError(
            f"MAT element at offset {position} runs past the file",
            offset=position,
            format_name="matlab",
        )
    data = buffer[position + 8 : position + 8 + size]
    next_position = position + 8 + ((size + 7) // 8) * 8
    return data_type, size, data, next_position


def _parse_mat_matrix(payload: bytes, endian: str) -> tuple[str, np.ndarray | None]:
    position = 0
    flags = 0
    dimensions: tuple[int, ...] = ()
    name = ""
    data_element: tuple[int, bytes] | None = None
    while position + 8 <= len(payload):
        data_type, _size, data, position = _read_mat_element(payload, position, endian)
        if data_type == 6:
            flags = int.from_bytes(data[:4], "little" if endian == "<" else "big")
        elif data_type == 5:
            count = len(data) // 4
            dimensions = tuple(
                int(value) for value in np.frombuffer(data, dtype=endian + "i4", count=count)
            )
        elif data_type == 1:
            name = data.decode("latin-1", errors="replace").rstrip("\x00")
        else:
            data_element = (data_type, data)
        if data_type == 0:
            break

    if not dimensions or data_element is None:
        return name, None

    matrix_class = flags & 0xFF
    is_complex = bool(flags & 0x0800)
    count = int(np.prod(dimensions))
    data_type, data = data_element

    if matrix_class == 4:  # char
        values = np.frombuffer(data, dtype=endian + "u2", count=min(count, len(data) // 2))
        text = (
            values.astype(np.uint16)
            .tobytes()
            .decode("utf-16-le" if endian == "<" else "utf-16-be", errors="replace")
        )
        return name, np.asarray([ord(char) for char in text], dtype=np.float64)

    if matrix_class not in NUMERIC_CLASSES:
        return name, None
    code, width = NUMERIC_CLASSES[matrix_class]
    dtype = endian + code
    needed = count * width * (2 if is_complex else 1)
    if len(data) < needed:
        raise FormatError(
            f"MAT matrix {name!r} has {len(data)} bytes, expected {needed}",
            format_name="matlab",
        )
    values = np.frombuffer(data, dtype=dtype, count=count).astype(np.float64)
    values = values.reshape(dimensions, order="F")
    if is_complex:
        imaginary = np.frombuffer(data, dtype=dtype, count=count, offset=count * width).astype(
            np.float64
        )
        values = values + 1j * imaginary.reshape(dimensions, order="F")
        values = np.abs(values)
    return name, values


def _select_arrays(
    arrays: dict[str, np.ndarray], metadata: Metadata
) -> tuple[np.ndarray, np.ndarray, str | None, str | None, str | None]:
    numeric = {}
    for name, values in arrays.items():
        if values is None or not values.size:
            continue
        array = np.asarray(values, dtype=np.float64)
        if array.ndim == 2 and 1 in array.shape:
            array = array.reshape(-1)
        numeric[name] = array
    if not numeric:
        raise FormatError("MAT-file contains no usable numeric arrays", format_name="matlab")

    matrices = [(name, value) for name, value in numeric.items() if value.ndim >= 2]
    if matrices:
        name, values = max(matrices, key=lambda item: item[1].size)
        x_name, x = _find_axis(numeric, values)
        if x is None:
            x = np.arange(values.shape[0], dtype=np.float64)
        if values.ndim > 2:
            if values.shape[0] == x.size:
                y = values.reshape(x.size, -1)
            elif values.shape[-1] == x.size:
                y = np.moveaxis(values, -1, 0).reshape(x.size, -1)
            else:
                y = values.reshape(values.shape[0], -1)
                x = np.arange(y.shape[0], dtype=np.float64)
        elif values.shape[0] == x.size:
            y = values
        elif values.shape[1] == x.size:
            y = values.T
        else:
            x = np.arange(values.shape[0], dtype=np.float64)
            y = values
        return x, y, x_name, name, _axis_unit(x_name)

    x_name, x = _find_axis(numeric, None)
    vectors = [(name, value) for name, value in numeric.items() if name != x_name]
    if not vectors:
        vectors = [(name, value) for name, value in numeric.items()]
        x = np.arange(vectors[0][1].size, dtype=np.float64)
        x_name = None
    if x is None:
        raise FormatError(
            _no_axis_message(metadata, sorted(name for name, _value in vectors)),
            format_name="matlab",
        )
    length = min([x.size] + [value.size for _, value in vectors])
    x = x[:length]
    y_values = [value[:length] for _, value in vectors]
    y = y_values[0] if len(y_values) == 1 else np.column_stack(y_values)
    return x, y, x_name, vectors[0][0] if len(vectors) == 1 else None, _axis_unit(x_name)


def _no_axis_message(metadata: Metadata, names: list[str]) -> str:
    """Explain why a file that holds only 1-D arrays has no axis."""
    container = "MAT v7.3 file" if metadata.get("mat.container") == "hdf5" else "MAT-file"
    listed = ", ".join(names) if names else "none"
    return (
        f"the {container} has no independent variable array: found the 1-D "
        f"variable(s) {listed} but none is an axis variable "
        f"({', '.join(AXIS_NAMES)})"
    )


def _find_axis(
    arrays: dict[str, np.ndarray], matrix: np.ndarray | None
) -> tuple[str | None, np.ndarray | None]:
    preferred = [
        (name, value)
        for name, value in arrays.items()
        if value.ndim == 1 and name.strip().lower() in AXIS_NAMES
    ]
    if matrix is not None and matrix.ndim >= 2:
        preferred.sort(
            key=lambda item: item[1].size in (matrix.shape[0], matrix.shape[-1]),
            reverse=True,
        )
    if preferred:
        return preferred[0][0], preferred[0][1]
    if matrix is not None:
        for name, value in arrays.items():
            if value.ndim == 1 and value.size == matrix.shape[0]:
                return name, value
    return None, None


def _axis_unit(name: str | None) -> str | None:
    if name is None:
        return None
    lowered = name.strip().lower()
    if "wavenumber" in lowered or lowered in {"wn", "cm-1"}:
        return "cm-1"
    if "wavelength" in lowered or lowered in {"nm", "lambda"}:
        return "nm"
    return None


@dataclass
class _RValue:
    value: Any
    attrs: dict[str, Any] = field(default_factory=dict)


class _RReader:
    """A minimal R serialization reader for numeric vectors and data frames."""

    def __init__(self, buffer: bytes) -> None:
        self.buffer = buffer
        self.position = 0

    def read_int(self) -> int:
        if self.position + 4 > len(self.buffer):
            raise FormatError("truncated RData integer", format_name="matlab")
        value = struct.unpack_from(">i", self.buffer, self.position)[0]
        self.position += 4
        return value

    def read_double(self) -> float:
        if self.position + 8 > len(self.buffer):
            raise FormatError("truncated RData double", format_name="matlab")
        value = struct.unpack_from(">d", self.buffer, self.position)[0]
        self.position += 8
        return value

    def read_bytes(self, count: int) -> bytes:
        if count < 0 or self.position + count > len(self.buffer):
            raise FormatError("truncated RData byte string", format_name="matlab")
        value = self.buffer[self.position : self.position + count]
        self.position += count
        return value

    def parse(self) -> Any:
        return self._sexp()

    def _sexp(self) -> Any:
        flags = self.read_int()
        data_type = flags & 0xFF
        if data_type == R_NILVALUE:
            return None
        if data_type == R_REFSXP:
            self.read_int()
            return None
        if data_type in (R_SYMSXP, R_CHARSXP):
            return _RValue(self._charsxp())
        if data_type == R_LISTSXP:
            return self._pairlist(flags)
        if data_type in (R_LGLSXP, R_INTSXP):
            length = self.read_int()
            values = [self.read_int() for _ in range(max(0, length))]
            value = _RValue(np.asarray(values, dtype=np.float64))
        elif data_type == R_REALSXP:
            length = self.read_int()
            value = _RValue(np.asarray([self.read_double() for _ in range(max(0, length))]))
        elif data_type == R_CPLXSXP:
            length = self.read_int()
            values = [
                complex(self.read_double(), self.read_double()) for _ in range(max(0, length))
            ]
            value = _RValue(np.asarray(values))
        elif data_type == R_STRSXP:
            length = self.read_int()
            value = _RValue([self._sexp() for _ in range(max(0, length))])
        elif data_type in (R_VECSXP, R_EXPRSXP):
            length = self.read_int()
            value = _RValue([self._sexp() for _ in range(max(0, length))])
        elif data_type == R_RAWSXP:
            length = self.read_int()
            value = _RValue(np.frombuffer(self.read_bytes(length), dtype=np.uint8))
        else:
            raise FormatError(f"unsupported RData SEXP type {data_type}", format_name="matlab")
        if flags & R_HAS_ATTR:
            value.attrs = self._pairlist()
        return value

    def _charsxp(self) -> str:
        length = self.read_int()
        if length == -1:
            return ""
        return self.read_bytes(length).decode("utf-8", errors="replace")

    def _pairlist(self, first_flags: int | None = None) -> dict[str, Any]:
        items: dict[str, Any] = {}
        flags = self.read_int() if first_flags is None else first_flags
        while (flags & 0xFF) == R_LISTSXP:
            tag = None
            if flags & R_HAS_TAG:
                tag_value = self._sexp()
                tag = tag_value.value if isinstance(tag_value, _RValue) else tag_value
            car = self._sexp()
            if tag is not None:
                items[str(tag)] = car
            flags = self.read_int()
        if (flags & 0xFF) != R_NILVALUE:
            raise FormatError("unterminated RData pairlist", format_name="matlab")
        return items


def _read_rdata(buffer: bytes, *, source_path: str) -> Dataset:
    raw = buffer
    if raw.startswith(GZIP_SIGNATURE):
        try:
            raw = gzip.decompress(raw)
        except OSError as exc:
            raise FormatError("invalid gzip-wrapped RData file", format_name="matlab") from exc
    if not raw.startswith(RDATA_SIGNATURES):
        raise FormatError("the file is not an RData serialization", format_name="matlab")
    if raw[5:7] != b"X\n":
        raise FormatError("ASCII RData is not supported", format_name="matlab")

    # R writes three big-endian integers after "RDX2\nX\n": the serialization
    # format version, the writer's R version and the minimum reader version.
    version_block = 7
    if len(raw) < version_block + 12:
        raise FormatError(
            "truncated RData version block",
            offset=version_block,
            format_name="matlab",
        )
    serialization_version, writer_version, min_reader_version = struct.unpack_from(
        ">iii", raw, version_block
    )
    if serialization_version not in (2, 3):
        raise FormatError(
            f"unsupported RData serialization version {serialization_version}",
            offset=version_block,
            format_name="matlab",
        )

    reader = _RReader(raw[version_block + 12 :])
    root = reader.parse()
    arrays: dict[str, np.ndarray] = {}
    _collect_rdata(root, "data", arrays)
    numeric = {
        key: np.asarray(value, dtype=np.float64)
        for key, value in arrays.items()
        if np.asarray(value).dtype.kind in "fiu" and np.asarray(value).size
    }
    if not numeric:
        raise FormatError("RData contains no numeric vectors or matrices", format_name="matlab")

    metadata = Metadata()
    metadata["rdata.serialization_version"] = serialization_version
    metadata["rdata.writer_version"] = _r_version(writer_version)
    metadata["rdata.min_reader_version"] = _r_version(min_reader_version)
    metadata["mat.variables"] = sorted(numeric)
    x, y, x_name, y_name, unit = _select_arrays(numeric, metadata)
    metadata["mat.x_variable"] = x_name
    metadata["mat.y_variable"] = y_name
    metadata["mat.container"] = "rdata"

    provenance = Provenance(
        format_name="matlab",
        producer="R",
        source_path=source_path,
        notes=("RData serialization",),
    )
    return Dataset(
        x=Axis(x, unit=unit, label=x_name),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _r_version(value: int) -> str:
    """Decode R's packed version integer (for example 0x040301 -> 4.3.1)."""
    return f"{(value >> 16) & 0xFF}.{(value >> 8) & 0xFF}.{value & 0xFF}"


def _collect_rdata(value: Any, name: str, out: dict[str, np.ndarray]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _collect_rdata(child, key, out)
        return
    if not isinstance(value, _RValue):
        return

    attrs = value.attrs
    dimensions = attrs.get("dim")
    if isinstance(value.value, np.ndarray):
        array = value.value
        if isinstance(dimensions, _RValue) and isinstance(dimensions.value, np.ndarray):
            shape = tuple(int(size) for size in dimensions.value)
            if int(np.prod(shape)) == array.size:
                array = array.reshape(shape, order="F")
        out[name] = array
        return

    if isinstance(value.value, list):
        names = attrs.get("names")
        labels: list[str] = []
        if isinstance(names, _RValue) and isinstance(names.value, list):
            labels = [
                str(item.value) if isinstance(item, _RValue) else str(item) for item in names.value
            ]
        for index, child in enumerate(value.value):
            child_name = labels[index] if index < len(labels) else f"{name}_{index}"
            _collect_rdata(child, child_name, out)
