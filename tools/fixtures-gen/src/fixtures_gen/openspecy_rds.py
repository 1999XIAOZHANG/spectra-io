"""Deterministic OpenSpecy ``.rds`` fixture generator.

The fixtures are written by hand from the public R serialization format: no R
installation and no OpenSpecy code are needed. ``saveRDS()`` appends three
big-endian integers to the ``X\\n`` header and then writes the object as an XDR
SEXP stream.
"""

from __future__ import annotations

import bz2
import gzip
import lzma
import math
import struct
from pathlib import Path

#: Serialization format version written by the fixtures.
SERIALIZATION_VERSION = 3

#: R 4.3.1 and the oldest reader accepted by that release.
R_WRITER_VERSION = 0x040301
R_MIN_READER_VERSION = 0x030500

#: SEXP type codes used below (R Internals, "Serialization Formats").
R_SYMSXP = 1
R_LISTSXP = 2
R_CHARSXP = 9
R_INTSXP = 13
R_REALSXP = 14
R_STRSXP = 16
R_VECSXP = 19
R_ALTREP_SXP = 238
R_NILVALUE_SXP = 254

FLAG_HAS_ATTR = 1 << 9
FLAG_HAS_TAG = 1 << 10
FLAG_LEVELS_SHIFT = 12

NA_INTEGER = -(2**31)


def _flags(type_code: int, *, has_attr: bool = False, has_tag: bool = False) -> bytes:
    value = type_code
    if has_attr:
        value |= FLAG_HAS_ATTR
    if has_tag:
        value |= FLAG_HAS_TAG
    return struct.pack(">i", value)


def _int(value: int) -> bytes:
    return struct.pack(">i", value)


def _double(value: float) -> bytes:
    return struct.pack(">d", value)


def _charsxp(text: str, encoding: int = 1) -> bytes:
    raw = text.encode("utf-8")
    flags = R_CHARSXP | (encoding << FLAG_LEVELS_SHIFT)
    return struct.pack(">i", flags) + _int(len(raw)) + raw


def _symbol(name: str) -> bytes:
    return _flags(R_SYMSXP) + _charsxp(name)


def _string_vector(values: list[str]) -> bytes:
    payload = b"".join(_charsxp(value) for value in values)
    return _flags(R_STRSXP) + _int(len(values)) + payload


def _real_vector(values: list[float], attributes: bytes = b"") -> bytes:
    payload = b"".join(_double(value) for value in values)
    flags = _flags(R_REALSXP, has_attr=bool(attributes))
    return flags + _int(len(values)) + payload + attributes


def _int_vector(values: list[int], attributes: bytes = b"") -> bytes:
    payload = b"".join(_int(value) for value in values)
    flags = _flags(R_INTSXP, has_attr=bool(attributes))
    return flags + _int(len(values)) + payload + attributes


def _attributes(
    pairs: list[tuple[str, bytes]],
    symbols: _SymbolTable | None = None,
) -> bytes:
    """Encode a pairlist of symbol-tagged attributes, ending in NILVALUE."""
    payload = b""
    for name, value in pairs:
        tag = symbols.symbol(name) if symbols is not None else _symbol(name)
        payload += _flags(R_LISTSXP, has_tag=True) + tag + value
    return payload + _flags(R_NILVALUE_SXP)


def _list(items: list[bytes], attributes: bytes = b"") -> bytes:
    flags = _flags(R_VECSXP, has_attr=bool(attributes))
    return flags + _int(len(items)) + b"".join(items) + attributes


def _data_frame_attributes(
    column_names: list[str],
    rows: int,
    class_names: list[str],
    symbols: _SymbolTable | None = None,
) -> bytes:
    return _attributes(
        [
            ("names", _string_vector(column_names)),
            ("class", _string_vector(class_names)),
            ("row.names", _int_vector([NA_INTEGER, -rows])),
        ],
        symbols,
    )


def _table(
    columns: dict[str, bytes],
    rows: int,
    class_names: list[str],
    symbols: _SymbolTable | None = None,
) -> bytes:
    attributes = _data_frame_attributes(list(columns), rows, class_names, symbols)
    return _list(list(columns.values()), attributes)


class _SymbolTable:
    """Re-use symbols through REFSXP, the way R serializes version 3."""

    def __init__(self) -> None:
        self._index: dict[str, int] = {}

    def symbol(self, name: str) -> bytes:
        index = self._index.get(name)
        if index is not None:
            return struct.pack(">i", (index << 8) | 255)
        self._index[name] = len(self._index) + 1
        return _symbol(name)


def _wavenumber(points: int, *, step: float = 10.0, start: float = 400.0) -> list[float]:
    return [round(start + step * index, 6) for index in range(points)]


def _spectrum(index: int, points: int) -> list[float]:
    values = []
    for point in range(points):
        centre = 700.0 + 80.0 * index
        peak = math.exp(-((((400.0 + 10.0 * point) - centre) / 90.0) ** 2))
        values.append(round(peak * (index + 1), 8))
    return values


def build_openspecy_object(
    *,
    points: int = 24,
    series: int = 3,
    version: int = SERIALIZATION_VERSION,
    reuse_symbols: bool = False,
) -> bytes:
    """Serialize an OpenSpecy list object (wavenumber/spectra/metadata)."""
    symbols = _SymbolTable() if reuse_symbols and version >= 3 else None
    spectra = {
        f"spectrum_{index + 1}": _real_vector(_spectrum(index, points)) for index in range(series)
    }
    metadata = {
        "id": _string_vector([f"spec-{index + 1:03d}" for index in range(series)]),
        "spectrum_type": _string_vector(["ftir", "raman", "ftir"][:series]),
        "spectrum_identity": _string_vector(["polyethylene", "polystyrene", "pet"][:series]),
        "n_points": _int_vector([points] * series),
    }
    root = _list(
        [
            _real_vector(_wavenumber(points)),
            _table(spectra, points, ["data.table", "data.frame"], symbols),
            _table(metadata, series, ["data.table", "data.frame"], symbols),
        ],
        _attributes(
            [
                ("names", _string_vector(["wavenumber", "spectra", "metadata"])),
                ("class", _string_vector(["OpenSpecy"])),
            ],
            symbols,
        ),
    )
    return _stream(root, version)


def build_openspecy_rds(
    *,
    points: int = 24,
    series: int = 3,
    compression: str = "gzip",
    version: int = SERIALIZATION_VERSION,
    reuse_symbols: bool = False,
) -> bytes:
    """Serialize an OpenSpecy object and apply the requested compression."""
    stream = build_openspecy_object(
        points=points,
        series=series,
        version=version,
        reuse_symbols=reuse_symbols,
    )
    if compression == "gzip":
        return gzip.compress(stream, mtime=0)
    if compression == "bzip2":
        return bz2.compress(stream)
    if compression == "xz":
        return lzma.compress(stream)
    if compression == "none":
        return stream
    raise ValueError(f"unknown compression {compression!r}")


def build_dataframe_rds(
    *,
    points: int = 12,
    series: int = 2,
    decreasing: bool = False,
) -> bytes:
    """Serialize a plain data frame with a wavenumber column."""
    axis = _wavenumber(points)
    if decreasing:
        axis = list(reversed(axis))
    columns: dict[str, bytes] = {"wavenumber": _real_vector(axis)}
    for index in range(series):
        values = _spectrum(index, points)
        columns[f"sample_{index + 1}"] = _real_vector(
            list(reversed(values)) if decreasing else values
        )
    root = _table(columns, points, ["data.frame"])
    return gzip.compress(_stream(root), mtime=0)


def build_altrep_rds(*, points: int = 8) -> bytes:
    """Serialize a list whose first element is a compact integer sequence."""
    info = (
        _flags(R_LISTSXP)
        + _symbol("compact_intseq")
        + _flags(R_LISTSXP)
        + _symbol("base")
        + _flags(R_LISTSXP)
        + _int_vector([1])
        + _flags(R_NILVALUE_SXP)
    )
    state = _real_vector([float(points), 1.0, 1.0])
    altrep = _flags(R_ALTREP_SXP) + info + state + _flags(R_NILVALUE_SXP)
    root = _list(
        [altrep, _real_vector(_spectrum(0, points))],
        _attributes([("names", _string_vector(["wavenumber", "intensity"]))]),
    )
    return _stream(root)


def _stream(root: bytes, version: int = SERIALIZATION_VERSION) -> bytes:
    header = b"X\n" + _int(version) + _int(R_WRITER_VERSION) + _int(R_MIN_READER_VERSION)
    if version >= 3:
        encoding = b"UTF-8"
        header += _int(len(encoding)) + encoding
    return header + root


def build_numeric_table_rds(columns: dict[str, list[float]]) -> bytes:
    """Serialize a data frame of numeric columns, for edge case tests."""
    if not columns:
        raise ValueError("a table needs at least one column")
    rows = {len(values) for values in columns.values()}
    if len(rows) != 1:
        raise ValueError("all columns must have the same length")
    body = {name: _real_vector(values) for name, values in columns.items()}
    root = _table(body, rows.pop(), ["data.frame"])
    return gzip.compress(_stream(root), mtime=0)


def build_raw_rds(payload: bytes, *, version: int = SERIALIZATION_VERSION) -> bytes:
    """Wrap raw SEXP bytes in a serialization header, for error path tests."""
    return _stream(payload, version)


def generate_openspecy_rds(path: Path | str) -> None:
    """Write a deterministic gzip-compressed OpenSpecy ``.rds`` fixture."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build_openspecy_rds())
