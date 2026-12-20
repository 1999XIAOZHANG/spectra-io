"""Read ENVI hyperspectral cubes and ERDAS LAN images.

An ENVI cube is a binary payload plus a sibling plain-text header. The header
declares the shape (``samples``, ``lines``, ``bands``), the storage type
(``data type``, ``byte order``), the interleave and, optionally, the band
wavelengths. The payload is therefore read as one three-dimensional signal:
``dims=(row, col, x)``.

An ERDAS LAN image carries its geometry in a 128 byte ``HEAD74`` header and
stores uint16 BIL samples. It has no wavelength table, so the band axis is a
plain index.

Both formats must not be flattened into one record per pixel: a 145 x 145 x 220
LAN image is 21025 spectra, which would make a Dataset unusable.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import numpy as np
from spectra_io import (
    LAZY_ACTIVE,
    LAZY_REASON,
    LAZY_REQUESTED,
    Axis,
    Dataset,
    FormatError,
    LazyArray,
    MemmapSpec,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    BYTE_ORDER_BIG,
    BYTE_ORDER_LITTLE,
    CUBE_DIMS,
    DATA_TYPES,
    DEFAULT_INTERLEAVE,
    DIM_COL,
    DIM_ROW,
    DIM_X,
    HEADER_MAGIC,
    HEADER_SUFFIX,
    INTERLEAVE_BIL,
    INTERLEAVE_BIP,
    INTERLEAVE_BSQ,
    INTERLEAVES,
    KEY_BANDS,
    KEY_BYTE_ORDER,
    KEY_DATA_FILE,
    KEY_DATA_TYPE,
    KEY_HEADER_OFFSET,
    KEY_INTERLEAVE,
    KEY_LINES,
    KEY_SAMPLES,
    KEY_WAVELENGTH,
    KEY_WAVELENGTH_UNITS,
    LAN_BANDS_OFFSET,
    LAN_COLS_OFFSET,
    LAN_DTYPE,
    LAN_HEADER_SIZE,
    LAN_MAGIC,
    LAN_ROWS_OFFSET,
    WAVELENGTH_SOURCE_BAND_INDEX,
    WAVELENGTH_SOURCE_HEADER,
    WAVELENGTH_SOURCE_KEY,
)

#: ``key = value`` lines; comment lines start with ``;``.
LINE_RE = re.compile(r"^\s*([^=;]+?)\s*=\s*(.*)$")
INTEGER_RE = re.compile(r"[-+]?\d+")


def read_cube(path: Path | str, *, lazy: bool = False) -> Dataset:
    """Read an ENVI cube or an ERDAS LAN image into a Dataset.

    ``lazy=True`` maps an ENVI payload instead of reading it, so one band can be
    accessed without loading the cube. ERDAS LAN stays eager in 1.6 and says so
    through ``metadata["lazy.reason"]``.
    """
    path = Path(path)
    head = _read_head(path)
    if head == LAN_MAGIC:
        dataset = read_lan(path)
        if lazy:
            dataset.metadata[LAZY_REQUESTED] = True
            dataset.metadata[LAZY_ACTIVE] = False
            dataset.metadata[LAZY_REASON] = (
                "ERDAS LAN is not memory-mapped in 1.6; read it eagerly"
            )
        return dataset
    if path.suffix.lower() == ".lan":
        raise FormatError(
            "not an ERDAS LAN file: the HEAD74 signature is missing; "
            "export the image as ENVI or GeoTIFF instead",
            format_name="envi-cube",
        )
    return read_envi(path, lazy=lazy)


def _read_head(path: Path) -> bytes:
    """Read only the LAN signature bytes instead of the whole payload."""
    try:
        with open(path, "rb") as handle:
            return handle.read(len(LAN_MAGIC))
    except OSError as exc:
        raise FormatError(
            f"cannot read {path.name}: {exc}",
            format_name="envi-cube",
        ) from exc


def read_envi(path: Path | str, *, lazy: bool = False) -> Dataset:
    """Read an ENVI ``.dat``/``.img`` payload described by a sibling header."""
    path = Path(path)
    header_path = _header_path(path)
    if header_path is None:
        raise FormatError(
            f"the ENVI header for {path.name} is missing: expected "
            f"{path.with_suffix(HEADER_SUFFIX).name} next to the payload; "
            "export the cube with its .hdr file or convert it to a table",
            format_name="envi-cube",
        )
    header = parse_header(header_path.read_text(encoding="utf-8", errors="replace"))

    samples = _positive_int(header, KEY_SAMPLES)
    lines = _positive_int(header, KEY_LINES)
    bands = _positive_int(header, KEY_BANDS)
    if samples is None or lines is None or bands is None:
        raise FormatError(
            "the ENVI header must declare positive samples, lines and bands",
            format_name="envi-cube",
        )

    data_type = _positive_int(header, KEY_DATA_TYPE)
    if data_type is None or data_type not in DATA_TYPES:
        raise FormatError(
            f"unsupported ENVI data type {header.get(KEY_DATA_TYPE)!r}; "
            f"supported codes are {sorted(DATA_TYPES)}",
            format_name="envi-cube",
        )

    interleave = (_text_value(header, KEY_INTERLEAVE) or DEFAULT_INTERLEAVE).strip().lower()
    if interleave not in INTERLEAVES:
        raise FormatError(
            f"unsupported ENVI interleave {interleave!r}; expected bsq, bil or bip",
            format_name="envi-cube",
        )

    byte_order = _int_value(header.get(KEY_BYTE_ORDER), default=BYTE_ORDER_LITTLE)
    if byte_order not in (BYTE_ORDER_LITTLE, BYTE_ORDER_BIG):
        raise FormatError(
            f"unsupported ENVI byte order {byte_order!r}; expected 0 or 1",
            format_name="envi-cube",
        )
    base_dtype = DATA_TYPES[data_type]
    if base_dtype == "u1":
        # A one byte type has no byte order; tabulating it with a prefix would
        # produce ">u1"/"<u1", which is valid but needlessly confusing.
        dtype = "u1"
    elif byte_order == BYTE_ORDER_BIG:
        dtype = ">" + base_dtype
    else:
        dtype = "<" + base_dtype

    offset = _int_value(header.get(KEY_HEADER_OFFSET), default=0)
    if offset < 0:
        raise FormatError("the ENVI header offset must not be negative", format_name="envi-cube")

    payload_path = _payload_path(path, header)
    reason: str | None = None
    if lazy:
        values, reason = _read_cube_lazy(
            payload_path,
            samples=samples,
            lines=lines,
            bands=bands,
            interleave=interleave,
            dtype=dtype,
            offset=offset,
        )
    else:
        values = None
    if values is None:
        values = _read_cube_eager(
            payload_path,
            samples=samples,
            lines=lines,
            bands=bands,
            interleave=interleave,
            dtype=dtype,
            offset=offset,
        )

    wavelengths, source = _wavelengths(header, bands)
    if wavelengths is not None and wavelengths[0] > wavelengths[-1]:
        wavelengths = wavelengths[::-1].copy()
        if isinstance(values, LazyArray):
            # Reverse the mapped view instead of converting the whole cube.
            values = LazyArray(values.view[..., ::-1])
        else:
            values = values[..., ::-1].copy()
        reversed_axis = True
    else:
        reversed_axis = False
    if wavelengths is None:
        wavelengths = np.arange(bands, dtype=np.float64)

    unit = _text_value(header, KEY_WAVELENGTH_UNITS)
    metadata = _header_metadata(header)
    metadata[WAVELENGTH_SOURCE_KEY] = source
    metadata["envi.samples"] = samples
    metadata["envi.lines"] = lines
    metadata["envi.bands"] = bands
    metadata["envi.interleave"] = interleave
    metadata["envi.data_type"] = data_type
    metadata["envi.byte_order"] = byte_order
    if KEY_INTERLEAVE not in header:
        metadata["envi.interleave_defaulted"] = True
    if reversed_axis:
        metadata["x.reversed"] = True
    if reason is not None:
        metadata[LAZY_REQUESTED] = True
        metadata[LAZY_ACTIVE] = False
        metadata[LAZY_REASON] = reason

    signal = Signal(
        values=values,
        dims=CUBE_DIMS,
        coords={
            DIM_ROW: Axis(np.arange(lines, dtype=np.float64), label="row"),
            DIM_COL: Axis(np.arange(samples, dtype=np.float64), label="col"),
            DIM_X: Axis(wavelengths, unit=unit, label="wavelength"),
        },
        axis_dim=DIM_X,
        role="sample",
    )
    provenance = Provenance(
        format_name="envi-cube",
        producer="ENVI",
        source_path=str(path),
        notes=("ENVI standard cube", f"interleave={interleave}"),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


def read_lan(path: Path | str) -> Dataset:
    """Read an ERDAS LAN image as one three-dimensional signal."""
    path = Path(path)
    raw = path.read_bytes()
    if raw[: len(LAN_MAGIC)] != LAN_MAGIC:
        raise FormatError(
            "not an ERDAS LAN file: the HEAD74 signature is missing; "
            "export the image as ENVI or GeoTIFF instead",
            format_name="envi-cube",
        )
    if len(raw) < LAN_HEADER_SIZE:
        raise FormatError(
            f"the ERDAS LAN header needs {LAN_HEADER_SIZE} bytes but the file has {len(raw)}",
            format_name="envi-cube",
        )

    bands = struct.unpack_from("<I", raw, LAN_BANDS_OFFSET)[0]
    lines = struct.unpack_from("<I", raw, LAN_ROWS_OFFSET)[0]
    samples = struct.unpack_from("<I", raw, LAN_COLS_OFFSET)[0]
    if samples <= 0 or lines <= 0 or bands <= 0:
        raise FormatError(
            "the ERDAS LAN header declares an empty image "
            f"(samples={samples}, lines={lines}, bands={bands})",
            format_name="envi-cube",
        )

    count = samples * lines * bands
    itemsize = np.dtype(LAN_DTYPE).itemsize
    payload_start = LAN_HEADER_SIZE
    if len(raw) < payload_start + count * itemsize:
        raise FormatError(
            f"the ERDAS LAN payload holds {max(0, len(raw) - payload_start)} bytes "
            f"but the header declares {count * itemsize}",
            format_name="envi-cube",
        )

    flat = np.frombuffer(raw, dtype=LAN_DTYPE, count=count, offset=payload_start)
    # The payload is band interleaved by line: (line, band, sample).
    values = flat.reshape(lines, bands, samples).transpose(0, 2, 1).astype(np.float64)

    metadata = Metadata()
    metadata["erdas.format"] = "LAN"
    metadata["erdas.header_size"] = LAN_HEADER_SIZE
    metadata["erdas.samples"] = samples
    metadata["erdas.lines"] = lines
    metadata["erdas.bands"] = bands
    metadata["erdas.interleave"] = INTERLEAVE_BIL
    metadata["erdas.data_type"] = 12
    metadata[WAVELENGTH_SOURCE_KEY] = WAVELENGTH_SOURCE_BAND_INDEX

    signal = Signal(
        values=values,
        dims=CUBE_DIMS,
        coords={
            DIM_ROW: Axis(np.arange(lines, dtype=np.float64), label="row"),
            DIM_COL: Axis(np.arange(samples, dtype=np.float64), label="col"),
            DIM_X: Axis(np.arange(bands, dtype=np.float64), label="band"),
        },
        axis_dim=DIM_X,
        role="sample",
    )
    provenance = Provenance(
        format_name="envi-cube",
        producer="ERDAS Imagine",
        source_path=str(path),
        notes=("ERDAS LAN HEAD74 image", "band axis is a band index, no wavelength sidecar"),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


def parse_header(text: str) -> dict:
    """Parse an ENVI header into its key/value pairs.

    Keys are lower case. Values are integers, floats, lists of strings or
    plain strings. Comment lines and blank lines are ignored.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip().upper() != HEADER_MAGIC:
        raise FormatError("the file does not start with an ENVI header", format_name="envi-cube")

    header: dict = {}
    index = 1
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line or line.startswith(";"):
            continue
        match = LINE_RE.match(line)
        if match is None:
            continue
        key = match.group(1).strip().lower()
        value = match.group(2).strip()
        if value.startswith("{"):
            parts = [value]
            while index < len(lines) and not parts[-1].rstrip().endswith("}"):
                parts.append(lines[index].strip())
                index += 1
            value = " ".join(parts)
        if value.startswith("{") and value.endswith("}"):
            inner = value[1:-1].strip()
            header[key] = [part.strip() for part in inner.split(",") if part.strip()]
        elif INTEGER_RE.fullmatch(value):
            header[key] = int(value)
        else:
            number = _float(value)
            header[key] = number if number is not None else value
    return header


def detect(head: bytes, suffix: str = "") -> bool:
    """True for the ERDAS LAN signature and for binary ENVI ``.dat`` payloads.

    An ENVI payload carries no signature of its own: only the sibling ``.hdr``
    describes it, and detection never sees that file. ``.dat`` is shared with
    text exports (Horiba LabSpec, axis-first tables), so the payload is claimed
    only when its head is not text; a text ``.dat`` therefore keeps reaching the
    text plugins. ``.img`` and ``.lan`` stay extension and magic claims because
    no text format competes for them.
    """
    if head[: len(LAN_MAGIC)] == LAN_MAGIC:
        return True
    if suffix.lower() != ".dat":
        return False
    return not _looks_like_text(head)


def _looks_like_text(head: bytes) -> bool:
    """True when the head has no NUL bytes and decodes as UTF-8."""
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _header_path(path: Path) -> Path | None:
    """Find the ENVI header next to a payload."""
    candidates = (path.with_suffix(HEADER_SUFFIX), path.with_name(path.name + HEADER_SUFFIX))
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _payload_path(path: Path, header: dict) -> Path:
    """Resolve the payload declared by ``data file`` or fall back to the path."""
    declared = header.get(KEY_DATA_FILE)
    if isinstance(declared, str) and declared.strip():
        candidate = path.parent / declared.strip()
        if candidate.exists():
            return candidate
    return path


def _read_cube_eager(
    payload_path: Path,
    *,
    samples: int,
    lines: int,
    bands: int,
    interleave: str,
    dtype: str,
    offset: int,
) -> np.ndarray:
    try:
        raw = payload_path.read_bytes()
    except OSError as exc:
        raise FormatError(
            f"cannot read the ENVI payload {payload_path.name}: {exc}",
            format_name="envi-cube",
        ) from exc

    count = samples * lines * bands
    itemsize = np.dtype(dtype).itemsize
    needed = count * itemsize
    if len(raw) < offset + needed:
        raise FormatError(
            f"the ENVI payload {payload_path.name} holds {max(0, len(raw) - offset)} "
            f"bytes but the header declares {needed}",
            format_name="envi-cube",
        )

    flat = np.frombuffer(raw, dtype=dtype, count=count, offset=offset)
    return _to_cube(flat, samples=samples, lines=lines, bands=bands, interleave=interleave)


def _read_cube_lazy(
    payload_path: Path,
    *,
    samples: int,
    lines: int,
    bands: int,
    interleave: str,
    dtype: str,
    offset: int,
) -> tuple[LazyArray | None, str | None]:
    """Map the payload as a logical float64 cube, or state why it is loaded."""
    target = np.dtype(dtype)
    if target.itemsize > 1 and target.byteorder not in ("=", "|"):
        return None, (
            f"payload dtype {target.str} is not native; a byte-swapping view would "
            "silently reinterpret the data"
        )
    shape = _payload_shape(samples=samples, lines=lines, bands=bands, interleave=interleave)
    # MemmapSpec validates the file length, so a truncated payload fails here
    # instead of raising SIGBUS on first element access.
    try:
        view = MemmapSpec(path=payload_path, dtype=dtype, shape=shape, offset=offset).open()
    except FormatError as exc:
        raise FormatError(
            f"the ENVI payload {payload_path.name} does not fit the header: {exc}",
            format_name="envi-cube",
        ) from exc
    return LazyArray(_logical_view(view, interleave)), None


def _payload_shape(
    *,
    samples: int,
    lines: int,
    bands: int,
    interleave: str,
) -> tuple[int, int, int]:
    """The on-disk shape of one interleave."""
    if interleave == INTERLEAVE_BSQ:
        return (bands, lines, samples)
    if interleave == INTERLEAVE_BIL:
        return (lines, bands, samples)
    if interleave == INTERLEAVE_BIP:
        return (lines, samples, bands)
    raise FormatError(f"unsupported ENVI interleave {interleave!r}", format_name="envi-cube")


def _logical_view(view: np.memmap, interleave: str) -> np.memmap:
    """A zero-copy view in (line, sample, band) order."""
    if interleave == INTERLEAVE_BSQ:
        return view.transpose(1, 2, 0)
    if interleave == INTERLEAVE_BIL:
        return view.transpose(0, 2, 1)
    return view


def _to_cube(
    flat: np.ndarray,
    *,
    samples: int,
    lines: int,
    bands: int,
    interleave: str,
) -> np.ndarray:
    """Reshape a flat payload into (line, sample, band)."""
    if interleave == INTERLEAVE_BSQ:
        return flat.reshape(bands, lines, samples).transpose(1, 2, 0).astype(np.float64)
    if interleave == INTERLEAVE_BIL:
        return flat.reshape(lines, bands, samples).transpose(0, 2, 1).astype(np.float64)
    if interleave == INTERLEAVE_BIP:
        return flat.reshape(lines, samples, bands).astype(np.float64)
    raise FormatError(f"unsupported ENVI interleave {interleave!r}", format_name="envi-cube")


def _wavelengths(header: dict, bands: int) -> tuple[np.ndarray | None, str]:
    """Return the band wavelength axis and where it came from."""
    declared = header.get(KEY_WAVELENGTH)
    if isinstance(declared, list) and len(declared) == bands:
        try:
            return np.asarray([float(value) for value in declared], dtype=np.float64), (
                WAVELENGTH_SOURCE_HEADER
            )
        except ValueError:
            pass
    return None, WAVELENGTH_SOURCE_BAND_INDEX


def _header_metadata(header: dict) -> Metadata:
    """Copy the header into metadata without duplicating long lists."""
    metadata = Metadata()
    for key, value in header.items():
        if isinstance(value, list):
            metadata[f"envi.{key}"] = len(value)
        else:
            metadata[f"envi.{key}"] = value
    return metadata


def _positive_int(header: dict, key: str) -> int | None:
    value = _int_value(header.get(key), default=None)
    if value is None or value <= 0:
        return None
    return value


def _int_value(value: object, *, default: int | None) -> int | None:
    if isinstance(value, list) and len(value) == 1:
        # ENVI headers may wrap a single scalar in braces: ``data type = {4}``.
        value = value[0]
    if value is None:
        return default
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and INTEGER_RE.fullmatch(value.strip()):
        return int(value.strip())
    return default


def _float(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


def _text_value(header: dict, key: str) -> str | None:
    value = header.get(key)
    if isinstance(value, list) and len(value) == 1:
        # ``interleave = { bsq }`` is legal ENVI for a single token.
        value = value[0]
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None
