"""Read OpenSpecy ``.rds`` spectral objects."""

from __future__ import annotations

import bz2
import gzip
import lzma
import zlib
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    AXIS_LABEL,
    AXIS_NAMES,
    AXIS_UNIT,
    BZIP2_SIGNATURE,
    COMPRESSION_NONE,
    DETECTION_HEAD_BYTES,
    EXTENSIONS,
    GZIP_SIGNATURE,
    METADATA_PREFIX,
    OPENSPECY_METADATA_KEYS,
    OPENSPECY_SPECTRA_KEYS,
    OPENSPECY_WAVENUMBER_KEYS,
    PRODUCER,
    RDS_PREFIX,
    SERIALIZATION_HEADERS,
    SERIALIZATION_VERSIONS,
    SERIES_NAME_PREFIX,
    XZ_SIGNATURE,
)
from .sexp import (
    RdsObject,
    RSexp,
    as_float_array,
    as_list,
    as_strings,
    parse_rds,
)

FORMAT_NAME = "openspecy-rds"

COMPRESSION_GZIP = "gzip"
COMPRESSION_BZIP2 = "bzip2"
COMPRESSION_XZ = "xz"


def read_openspecy_rds(path: Path | str) -> Dataset:
    """Read an OpenSpecy ``.rds`` file into a Dataset."""
    path = Path(path)
    raw = path.read_bytes()
    return parse_openspecy_rds(raw, source_path=str(path))


def parse_openspecy_rds(raw: bytes, *, source_path: str | None = None) -> Dataset:
    """Read the bytes of an OpenSpecy ``.rds`` file into a Dataset."""
    stream, compression = decompress_rds(raw)
    parsed = parse_rds(stream)
    return dataset_from_rds(parsed, compression=compression, source_path=source_path)


def decompress_rds(raw: bytes) -> tuple[bytes, str]:
    """Undo the compression ``saveRDS()`` applied, returning (bytes, codec)."""
    try:
        if raw.startswith(GZIP_SIGNATURE):
            return gzip.decompress(raw), COMPRESSION_GZIP
        if raw.startswith(BZIP2_SIGNATURE):
            return bz2.decompress(raw), COMPRESSION_BZIP2
        if raw.startswith(XZ_SIGNATURE):
            return lzma.decompress(raw), COMPRESSION_XZ
    except (OSError, EOFError, lzma.LZMAError, zlib.error) as exc:
        raise FormatError(
            "invalid compression wrapper around the RDS stream",
            format_name=FORMAT_NAME,
        ) from exc
    return raw, COMPRESSION_NONE


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is a compressed RDS stream saved with a .rds name."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    prefix = _decompressed_prefix(head)
    if not prefix.startswith(tuple(SERIALIZATION_HEADERS)):
        return False
    header = prefix[:2]
    endian = SERIALIZATION_HEADERS[header]
    if len(prefix) < 6:
        return False
    version = int.from_bytes(prefix[2:6], "big" if endian == ">" else "little", signed=True)
    return version in SERIALIZATION_VERSIONS


def _decompressed_prefix(head: bytes) -> bytes:
    """Decompress just enough of the head to see the serialization header."""
    limit = DETECTION_HEAD_BYTES
    try:
        if head.startswith(GZIP_SIGNATURE):
            return zlib.decompressobj(zlib.MAX_WBITS | 16).decompress(head, limit)
        if head.startswith(BZIP2_SIGNATURE):
            return bz2.BZ2Decompressor().decompress(head, max_length=limit)
        if head.startswith(XZ_SIGNATURE):
            return lzma.LZMADecompressor().decompress(head, max_length=limit)
    except (OSError, EOFError, lzma.LZMAError, zlib.error):
        return b""
    return head[:limit]


def dataset_from_rds(
    parsed: RdsObject,
    *,
    compression: str = COMPRESSION_NONE,
    source_path: str | None = None,
) -> Dataset:
    """Turn a parsed RDS tree into a Dataset."""
    root = parsed.value
    if not isinstance(root, RSexp):
        raise FormatError("the .rds file does not contain an R object", format_name=FORMAT_NAME)

    metadata = Metadata()
    metadata[f"{RDS_PREFIX}.compression"] = compression
    metadata[f"{RDS_PREFIX}.serialization_version"] = parsed.serialization_version
    metadata[f"{RDS_PREFIX}.writer_version"] = parsed.writer_version
    metadata[f"{RDS_PREFIX}.min_reader_version"] = parsed.min_reader_version
    if parsed.native_encoding:
        metadata[f"{RDS_PREFIX}.native_encoding"] = parsed.native_encoding
    classes = root.class_names()
    if classes:
        metadata[f"{RDS_PREFIX}.object_class"] = list(classes)

    extraction = _extract_spectra(root)
    axis_values, matrix, series_names = extraction.axis, extraction.matrix, extraction.names
    metadata[f"{METADATA_PREFIX}.variant"] = extraction.variant
    metadata[f"{METADATA_PREFIX}.wavenumber_column"] = extraction.axis_name
    metadata[f"{METADATA_PREFIX}.series_names"] = list(series_names)
    if extraction.metadata:
        metadata[f"{METADATA_PREFIX}.metadata"] = extraction.metadata
    if extraction.column_attributes:
        metadata[f"{METADATA_PREFIX}.column_attributes"] = extraction.column_attributes
    if extraction.skipped:
        metadata[f"{METADATA_PREFIX}.skipped_columns"] = list(extraction.skipped)

    axis_values, matrix = _ascending(axis_values, matrix)

    y: np.ndarray = matrix[:, 0] if matrix.shape[1] == 1 else matrix
    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=source_path,
        spec_revision=f"R serialization version {parsed.serialization_version}",
        notes=("RDS container", "OpenSpecy spectral object"),
    )
    return Dataset(
        x=Axis(axis_values, unit=AXIS_UNIT, label=AXIS_LABEL),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


class _Extraction:
    """The pieces of an RDS tree that form a Dataset."""

    def __init__(
        self,
        axis: np.ndarray,
        matrix: np.ndarray,
        names: tuple[str, ...],
        *,
        variant: str,
        axis_name: str,
        metadata: dict[str, list[Any]] | None = None,
        column_attributes: dict[str, dict[str, Any]] | None = None,
        skipped: tuple[str, ...] = (),
    ) -> None:
        self.axis = axis
        self.matrix = matrix
        self.names = names
        self.variant = variant
        self.axis_name = axis_name
        self.metadata = metadata or {}
        self.column_attributes = column_attributes or {}
        self.skipped = skipped


def _extract_spectra(root: RSexp) -> _Extraction:
    components = _open_specy_components(root)
    if components is not None:
        return _extract_openspecy_list(*components)

    columns, names = _named_columns(root)
    if columns is not None:
        return _extract_column_table(columns, names)

    raise FormatError(
        "the .rds object is not an OpenSpecy spectral object: expected a list with "
        "wavenumber/spectra components or a data frame with a wavenumber column",
        format_name=FORMAT_NAME,
    )


def _open_specy_components(root: RSexp) -> tuple[str, Any, Any, Any] | None:
    """Return (wavenumber name, wavenumber, spectra, metadata) for a list."""
    items = as_list(root)
    if items is None:
        return None
    original = root.names()
    names = tuple(name.lower() for name in original)
    if not names:
        return None
    wave_index = _find_key(names, OPENSPECY_WAVENUMBER_KEYS)
    spectra_index = _find_key(names, OPENSPECY_SPECTRA_KEYS)
    if wave_index is None or spectra_index is None:
        return None
    metadata_index = _find_key(names, OPENSPECY_METADATA_KEYS)
    metadata = items[metadata_index] if metadata_index is not None else None
    return original[wave_index], items[wave_index], items[spectra_index], metadata


def _extract_openspecy_list(
    axis_name: str,
    wavenumber: Any,
    spectra: Any,
    metadata: Any,
) -> _Extraction:
    axis = as_float_array(wavenumber)
    if axis is None:
        raise FormatError(
            "the OpenSpecy wavenumber component is not a numeric vector",
            format_name=FORMAT_NAME,
        )
    table, names, skipped = _spectra_matrix(spectra)
    axis, table = _validate_axis(axis, table, len(names))

    metadata_columns = _metadata_columns(metadata, len(names))
    column_attributes = _column_attributes(_column_map(spectra))
    return _Extraction(
        axis,
        table,
        names,
        variant="openspecy-object",
        axis_name=axis_name,
        metadata=metadata_columns,
        column_attributes=column_attributes,
        skipped=skipped,
    )


def _extract_column_table(columns: dict[str, Any], names: tuple[str, ...]) -> _Extraction:
    axis_index = _find_axis_column(names)
    if axis_index is None:
        raise FormatError(
            "the .rds data frame has no wavenumber column; columns: " + ", ".join(names),
            format_name=FORMAT_NAME,
        )
    axis_name = names[axis_index]
    axis = as_float_array(columns[axis_name])
    if axis is None:
        raise FormatError(
            f"column {axis_name!r} is not numeric and cannot be the wavenumber axis",
            format_name=FORMAT_NAME,
        )

    series: list[np.ndarray] = []
    series_names: list[str] = []
    skipped: list[str] = []
    for name in names:
        if name == axis_name:
            continue
        values = as_float_array(columns[name])
        if values is None:
            skipped.append(name)
            continue
        series.append(values)
        series_names.append(name)
    if not series:
        raise FormatError(
            "the .rds data frame has no numeric spectra next to the wavenumber column",
            format_name=FORMAT_NAME,
        )
    lengths = {values.size for values in series}
    if lengths != {axis.size}:
        raise FormatError(
            "the spectra columns and the wavenumber column have different lengths",
            format_name=FORMAT_NAME,
        )
    table = np.column_stack(series)
    axis, table = _validate_axis(axis, table, len(series_names))
    return _Extraction(
        axis,
        table,
        tuple(series_names),
        variant="data-frame",
        axis_name=axis_name,
        column_attributes=_column_attributes(columns),
        skipped=tuple(skipped),
    )


def _spectra_matrix(node: Any) -> tuple[np.ndarray, tuple[str, ...], tuple[str, ...]]:
    """Read the spectra component: a matrix or a list of numeric columns."""
    if not isinstance(node, RSexp):
        raise FormatError("the OpenSpecy spectra component is empty", format_name=FORMAT_NAME)

    dim = as_float_array(node.attrs.get("dim"))
    if dim is not None and dim.size == 2:
        rows, columns = (int(value) for value in dim)
        values = as_float_array(node)
        if values is None or values.size != rows * columns:
            raise FormatError(
                "the OpenSpecy spectra matrix has an inconsistent dim attribute",
                format_name=FORMAT_NAME,
            )
        matrix = values.reshape((rows, columns), order="F")
        return matrix, _dimnames(node, columns), ()

    items = as_list(node)
    if items is None:
        raise FormatError(
            "the OpenSpecy spectra component is neither a matrix nor a list of columns",
            format_name=FORMAT_NAME,
        )
    names = node.names()
    series: list[np.ndarray] = []
    skipped: list[str] = []
    kept: list[str] = []
    for index, item in enumerate(items):
        values = as_float_array(item)
        name = names[index] if index < len(names) else f"{SERIES_NAME_PREFIX}{index}"
        if values is None:
            skipped.append(name)
            continue
        series.append(values)
        kept.append(name)
    if not series:
        raise FormatError(
            "the OpenSpecy spectra component has no numeric columns",
            format_name=FORMAT_NAME,
        )
    if len({values.size for values in series}) != 1:
        raise FormatError(
            "the OpenSpecy spectra columns have different lengths",
            format_name=FORMAT_NAME,
        )
    return np.column_stack(series), tuple(kept), tuple(skipped)


def _dimnames(node: RSexp, columns: int) -> tuple[str, ...]:
    dimnames = as_list(node.attrs.get("dimnames"))
    if not dimnames or len(dimnames) < 2:
        return tuple(f"{SERIES_NAME_PREFIX}{index}" for index in range(columns))
    names = as_strings(dimnames[1]) or ()
    return tuple(
        names[index] if index < len(names) and names[index] else f"{SERIES_NAME_PREFIX}{index}"
        for index in range(columns)
    )


def _named_columns(node: RSexp) -> tuple[dict[str, Any] | None, tuple[str, ...]]:
    columns = _column_map(node)
    names = node.names()
    if not columns or not names:
        return None, ()
    ordered = tuple(name for name in names if name in columns)
    if len(ordered) != len(columns):
        return None, ()
    return columns, ordered


def _column_map(node: Any) -> dict[str, Any]:
    """Map column names to nodes for a named list."""
    items = as_list(node)
    if items is None:
        return {}
    names = node.names()
    if not names or len(names) != len(items):
        return {}
    return {name: item for name, item in zip(names, items, strict=False)}


def _find_axis_column(names: tuple[str, ...]) -> int | None:
    normalised = [_normalise(name) for name in names]
    for candidate in AXIS_NAMES:
        key = _normalise(candidate)
        if key in normalised:
            return normalised.index(key)
    return None


def _find_key(names: tuple[str, ...], candidates: tuple[str, ...]) -> int | None:
    for candidate in candidates:
        if candidate in names:
            return names.index(candidate)
    return None


def _normalise(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("-", "_")


def _validate_axis(
    axis: np.ndarray,
    matrix: np.ndarray,
    series_count: int,
) -> tuple[np.ndarray, np.ndarray]:
    axis = np.asarray(axis, dtype=np.float64).ravel()
    if axis.size == 0:
        raise FormatError("the wavenumber vector is empty", format_name=FORMAT_NAME)
    if axis.size != matrix.shape[0]:
        raise FormatError(
            f"the wavenumber vector has {axis.size} values but the spectra have "
            f"{matrix.shape[0]} rows",
            format_name=FORMAT_NAME,
        )
    if matrix.shape[1] != series_count:
        raise FormatError(
            "the spectra matrix does not match the number of columns",
            format_name=FORMAT_NAME,
        )
    if not np.all(np.isfinite(axis)):
        raise FormatError(
            "the wavenumber vector contains non-finite values",
            format_name=FORMAT_NAME,
        )
    return axis, matrix


def _ascending(axis: np.ndarray, matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return an ascending axis and the rows of the matrix in the same order."""
    if axis.size < 2 or np.all(np.diff(axis) > 0):
        return axis, matrix
    if np.all(np.diff(axis) < 0):
        return axis[::-1], matrix[::-1, :]
    order = np.argsort(axis, kind="stable")
    return axis[order], matrix[order, :]


def _metadata_columns(node: Any, series_count: int) -> dict[str, list[Any]]:
    """Turn the OpenSpecy metadata component into column-oriented plain values."""
    columns = _column_map(node)
    result: dict[str, list[Any]] = {}
    for name, column in columns.items():
        values = _scalar_values(column)
        if values is None:
            continue
        if len(values) != series_count:
            continue
        result[name] = values
    return result


def _scalar_values(node: Any) -> list[Any] | None:
    """Convert a vector to a list of str/float/None; None when unsupported."""
    if not isinstance(node, RSexp):
        return None
    values = as_float_array(node)
    if values is not None:
        return [None if np.isnan(value) else float(value) for value in values]
    strings = as_strings(node)
    if strings is not None:
        return list(strings)
    return None


def _column_attributes(columns: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Collect scalar attributes attached to individual spectra columns."""
    result: dict[str, dict[str, Any]] = {}
    for name, column in columns.items():
        if not isinstance(column, RSexp):
            continue
        attrs: dict[str, Any] = {}
        for key, value in column.attrs.items():
            if key in {"names", "dim", "dimnames", "class", "row.names"}:
                continue
            scalar = _scalar_values(value)
            if scalar is not None:
                attrs[key] = scalar
            elif isinstance(value, RSexp) and value.kind == "character":
                attrs[key] = value.value
        if attrs:
            result[name] = attrs
    return result
