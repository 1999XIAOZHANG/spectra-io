"""Read Bruker BES3T (``.DSC``/``.DTA``) and legacy ESP (``.par``/``.spc``) EPR data.

Both formats are pairs: an ASCII descriptor and a headerless binary payload. The
reader resolves the pair from either the descriptor or the data file when called
directly, but format detection only ever sees the descriptor, because ``.dta``
and ``.spc`` are shared with unrelated instruments and carry no magic of their
own.

Nothing is guessed: a missing companion, an unknown item format, a missing byte
order or a truncated payload raises :class:`~spectra_io.FormatError` with an
export suggestion.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    BES3T_AXIS_KEYS,
    BES3T_AXIS_LINEAR,
    BES3T_AXIS_NONLINEAR,
    BES3T_AXIS_NTUP,
    BES3T_BYTE_ORDERS,
    BES3T_COMPLEX_TAGS,
    BES3T_DEVICE_PREFIX,
    BES3T_ITEM_FORMATS,
    BES3T_REAL,
    BES3T_REQUIRED_DESC_KEYS,
    BES3T_SECTIONS,
    ESP_BIT_2D,
    ESP_BIT_COMPLEX,
    ESP_LEGACY_DTYPE,
    ESP_WINEPR_DTYPE,
    FIELD_TO_MT,
    PASSTHROUGH_UNITS,
    TIME_TO_S,
    VENDOR,
)

FORMAT_NAME = "bruker-bes3t"

_SECTION_RE = re.compile(r"^#(\w+)\s+(\d+(?:\.\d+)*)")
_DEVICE_RE = re.compile(r"^\.DVC\s+([^,]+),\s*(\d+(?:\.\d+)*)")
_KEY_RE = re.compile(r"^(\w+)\W+(.*)$")

_SUGGESTION = "Export the spectrum as JCAMP-DX or CSV from the EPR software and read that instead."


def read_bruker_bes3t(path: Path | str) -> Dataset:
    """Read a BES3T or ESP pair into a Dataset.

    ``path`` may point at either side of the pair; the companion is resolved by
    stem in the same directory, case-insensitively.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".dsc", ".dta"):
        dsc_path, dta_path = _resolve_pair(path, (".dsc", ".dta"))
        return _read_bes3t(dsc_path, dta_path, source=path)
    if suffix in (".par", ".spc"):
        par_path, spc_path = _resolve_pair(path, (".par", ".spc"))
        return _read_esp(par_path, spc_path, source=path)
    raise FormatError(
        f"{path.name} is not a BES3T/ESP descriptor; expected .dsc/.dta or .par/.spc. "
        + _SUGGESTION,
        format_name=FORMAT_NAME,
    )


# --------------------------------------------------------------------------- #
# pair handling
# --------------------------------------------------------------------------- #


def _resolve_pair(path: Path, suffixes: tuple[str, ...]) -> tuple[Path, ...]:
    """Find both members of a descriptor/data pair, case-insensitively."""
    try:
        entries = list(path.parent.iterdir())
    except OSError as exc:
        raise FormatError(f"cannot list {path.parent}: {exc}", format_name=FORMAT_NAME) from exc

    found: dict[str, Path] = {}
    for entry in entries:
        if not entry.is_file():
            continue
        if entry.stem.lower() != path.stem.lower():
            continue
        suffix = entry.suffix.lower()
        if suffix in suffixes and suffix not in found:
            found[suffix] = entry

    missing = [suffix for suffix in suffixes if suffix not in found]
    if missing:
        raise FormatError(
            f"{path.name} is only one half of a Bruker EPR pair; missing "
            f"{', '.join(missing)} next to it. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    return tuple(found[suffix] for suffix in suffixes)


# --------------------------------------------------------------------------- #
# BES3T
# --------------------------------------------------------------------------- #


def _read_bes3t(dsc_path: Path, dta_path: Path, *, source: Path) -> Dataset:
    layers = _parse_bes3t_descriptor(dsc_path)
    desc = layers.get("DESC")
    if desc is None:
        raise FormatError(
            f"{dsc_path.name} has no #DESC layer; not a BES3T descriptor. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    missing = [key for key in BES3T_REQUIRED_DESC_KEYS if key not in desc]
    if missing:
        raise FormatError(
            f"{dsc_path.name} is missing the BES3T key(s) {', '.join(missing)}; "
            "refusing to guess the data layout. " + _SUGGESTION,
            format_name=FORMAT_NAME,
        )

    nx = _as_int(desc["XPTS"], "XPTS")
    ny = _as_int(desc.get("YPTS", 1), "YPTS")
    nz = _as_int(desc.get("ZPTS", 1), "ZPTS")
    if nx < 1 or ny < 1 or nz < 1:
        raise FormatError("BES3T dimensions must be positive", format_name=FORMAT_NAME)

    item = BES3T_ITEM_FORMATS.get(str(desc["IRFMT"]).strip().upper())
    if item is None:
        raise FormatError(
            f"unsupported BES3T IRFMT {desc['IRFMT']!r}. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    order_tag = str(desc["BSEQ"]).strip().upper()
    order = BES3T_BYTE_ORDERS.get(order_tag)
    if order is None:
        raise FormatError(
            f"unknown BES3T BSEQ {desc['BSEQ']!r}; cannot choose a byte order. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )

    complex_tag = str(desc["IKKF"]).strip().upper()
    is_complex = complex_tag in BES3T_COMPLEX_TAGS
    if not is_complex and complex_tag != BES3T_REAL:
        raise FormatError(
            f"unknown BES3T IKKF {desc['IKKF']!r}. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )

    dtype = np.dtype(item[0]).newbyteorder(order)
    items = nx * ny * nz * (2 if is_complex else 1)
    raw = dta_path.read_bytes()
    expected_bytes = items * dtype.itemsize
    if len(raw) < expected_bytes:
        raise FormatError(
            f"{dta_path.name} holds {len(raw)} bytes but the descriptor needs "
            f"{expected_bytes}; the pair is truncated. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    extra_bytes = len(raw) - expected_bytes
    values = np.frombuffer(raw, dtype=dtype, count=items)

    metadata = Metadata()
    for layer_name in sorted(BES3T_SECTIONS):
        layer = layers.get(layer_name)
        if layer:
            _flatten_layer(f"bes3t.{layer_name.lower()}", layer, metadata)
    metadata["bes3t.complex"] = is_complex
    metadata["bes3t.companion"] = dta_path.name
    if extra_bytes:
        metadata["bes3t.bytes_ignored"] = extra_bytes

    x_axis = _bes3t_axis(desc, "x", nx, metadata)
    if is_complex:
        values = values[0::2]  # keep the real channel; imaginary is interleaved

    if ny == 1 and nz == 1:
        values = values.reshape(nx)
        signal = Signal(
            values=values,
            dims=("x",),
            coords={"x": x_axis},
            role="sample",
            name="spectrum",
        )
    else:
        cube = values.reshape(nz, ny, nx)
        matrix = np.moveaxis(cube, -1, 0).reshape(nx, ny * nz)
        if nz == 1:
            series_axis = _bes3t_axis(desc, "y", ny, metadata)
        else:
            series_axis = Axis(np.arange(ny * nz, dtype=np.float64), label="series")
            metadata["bes3t.series.flattened_z"] = True
        signal = Signal(
            values=matrix,
            dims=("x", "series"),
            coords={"x": x_axis, "series": series_axis},
            role="sample",
            name="spectrum",
        )

    version = desc.get("_version", "")
    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=f"{VENDOR} BES3T",
        source_path=str(source),
        spec_revision=f"BES3T {version}".strip(),
        notes=("synthetic fixture only; no real instrument file verified",),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


def _parse_bes3t_descriptor(path: Path) -> dict[str, dict[str, object]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    layers: dict[str, dict[str, object]] = {}
    current: str | None = None
    device: str | None = None

    for line in _join_continuations(text.splitlines()):
        stripped = line.strip()
        if not stripped or stripped.startswith("*"):
            continue
        section = _SECTION_RE.match(stripped)
        if section:
            current = section.group(1).upper()
            if current not in BES3T_SECTIONS:
                raise FormatError(
                    f"{path.name} has an unknown BES3T layer #{current}. {_SUGGESTION}",
                    format_name=FORMAT_NAME,
                )
            layers.setdefault(current, {"_version": section.group(2)})
            device = None
            continue
        if stripped.startswith(BES3T_DEVICE_PREFIX):
            block = _DEVICE_RE.match(stripped)
            if block and current is not None:
                device = block.group(1).strip()
                layers[current][device] = {"_version": block.group(2)}
            continue
        pair = _KEY_RE.match(stripped)
        if not pair or current is None:
            continue
        key, value = pair.group(1), pair.group(2).strip()
        if device is not None and isinstance(layers[current].get(device), dict):
            layers[current][device][key] = value
        else:
            layers[current][key] = value
    return layers


def _join_continuations(lines: list[str]) -> list[str]:
    """Join descriptor lines that continue with a trailing backslash."""
    joined: list[str] = []
    pending = ""
    for line in lines:
        pending += line
        if pending.endswith("\\"):
            pending = pending[:-1]
            continue
        joined.append(pending)
        pending = ""
    if pending:
        joined.append(pending)
    return joined


def _flatten_layer(prefix: str, node: dict[str, object], metadata: Metadata) -> None:
    for key, value in node.items():
        if key == "_version":
            metadata[f"{prefix}.version"] = value
        elif isinstance(value, dict):
            nested = f"{prefix}.{key.lower()}"
            _flatten_layer(nested, value, metadata)
        else:
            metadata[f"{prefix}.{key.lower()}"] = value


def _bes3t_axis(
    desc: dict[str, object],
    dim: str,
    size: int,
    metadata: Metadata,
) -> Axis:
    _, min_key, wid_key, unit_key, typ_key = BES3T_AXIS_KEYS[dim]
    axis_type = str(desc.get(typ_key, BES3T_AXIS_LINEAR)).strip().upper() if size > 1 else ""
    if axis_type == BES3T_AXIS_NTUP:
        raise FormatError(
            f"BES3T {dim.upper()} axis is NTUP (arbitrary tuples); not supported. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    if axis_type == BES3T_AXIS_NONLINEAR:
        raise FormatError(
            f"BES3T {dim.upper()} axis is nonlinear (IGD) and needs a companion "
            f"coordinate file; not supported. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    if size == 1:
        return Axis([0.0], label=dim.upper())
    if min_key not in desc or wid_key not in desc:
        raise FormatError(
            f"BES3T {dim.upper()} axis is missing {min_key}/{wid_key}; refusing to guess. "
            + _SUGGESTION,
            format_name=FORMAT_NAME,
        )
    start = _as_float(desc[min_key], min_key)
    width = _as_float(desc[wid_key], wid_key)
    values = np.linspace(start, start + width, size)
    raw_unit = str(desc.get(unit_key, "")).strip()
    values, unit = normalize_axis(values, raw_unit)
    if raw_unit:
        metadata[f"bes3t.{dim}.unit_original"] = raw_unit
    return Axis(values, unit=unit, label=dim.upper())


# --------------------------------------------------------------------------- #
# legacy ESP
# --------------------------------------------------------------------------- #


def _read_esp(par_path: Path, spc_path: Path, *, source: Path) -> Dataset:
    params, has_dos = _parse_esp_par(par_path)
    if not params:
        raise FormatError(
            f"{par_path.name} has no ESP key/value lines. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )

    if has_dos:
        dtype = np.dtype(ESP_WINEPR_DTYPE[0])
        data_kind = "WinEPR float32 little-endian"
    else:
        order = str(params.get("BSEQ", "")).strip().upper()
        if order == "LIT":
            dtype = np.dtype(ESP_LEGACY_DTYPE[0].replace(">", "<"))
        else:
            dtype = np.dtype(ESP_LEGACY_DTYPE[0])
        data_kind = "ESP int32 big-endian"

    nx = _esp_int(params, "XPLS", "XPTS", "SSX")
    ny = _esp_int(params, "YPLS", "SSY", "YSPC", "YPTS")
    total = _esp_int(params, "ANZ")
    if total is None:
        if nx is None:
            raise FormatError(
                f"{par_path.name} has no XPTS/ANZ point count. {_SUGGESTION}",
                format_name=FORMAT_NAME,
            )
        total = nx * (ny or 1)
    if nx is None:
        nx = total if not ny else total // ny
    if nx < 1:
        raise FormatError("ESP point count is zero", format_name=FORMAT_NAME)

    jss = _esp_int(params, "JSS") or 0
    is_complex = bool(jss & ESP_BIT_COMPLEX)
    is_2d = bool(jss & ESP_BIT_2D) or (ny is not None and ny > 1)
    items = total * (2 if is_complex else 1)

    raw = spc_path.read_bytes()
    expected_bytes = items * dtype.itemsize
    if len(raw) < expected_bytes:
        raise FormatError(
            f"{spc_path.name} holds {len(raw)} bytes but the parameters need "
            f"{expected_bytes}; the pair is truncated. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    values = np.frombuffer(raw, dtype=dtype, count=items)
    if is_complex:
        values = values[0::2]

    metadata = Metadata()
    for key, value in params.items():
        metadata[f"esp.{key.lower()}"] = value
    metadata["esp.companion"] = spc_path.name
    metadata["esp.data_kind"] = data_kind
    metadata["esp.complex"] = is_complex
    metadata["esp.jss"] = jss
    extra_bytes = len(raw) - expected_bytes
    if extra_bytes:
        metadata["esp.bytes_ignored"] = extra_bytes

    x_axis = _esp_axis(params, nx, "X", metadata)
    if is_2d and ny and ny > 1:
        matrix = values.reshape(ny, nx).T
        y_axis = _esp_axis(params, ny, "Y", metadata)
        signal = Signal(
            values=matrix,
            dims=("x", "series"),
            coords={"x": x_axis, "series": y_axis},
            role="sample",
            name="spectrum",
        )
    else:
        signal = Signal(
            values=values.reshape(nx),
            dims=("x",),
            coords={"x": x_axis},
            role="sample",
            name="spectrum",
        )

    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=f"{VENDOR} ESP/WinEPR",
        source_path=str(source),
        spec_revision="ESP/WinEPR",
        notes=("synthetic fixture only; no real instrument file verified",),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


def _parse_esp_par(path: Path) -> tuple[dict[str, str], bool]:
    params: dict[str, str] = {}
    has_dos = False
    text = path.read_text(encoding="utf-8", errors="replace")
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        if line.upper().startswith("DOS"):
            has_dos = True
        parts = line.split(None, 1)
        key = parts[0].upper()
        value = parts[1].strip().strip('"') if len(parts) > 1 else ""
        params[key] = value
    return params, has_dos


def _esp_axis(params: dict[str, str], size: int, prefix: str, metadata: Metadata) -> Axis:
    unit_raw = str(params.get(f"{prefix}UNI", "")).strip()
    if prefix.upper() == "X":
        gst = _esp_float(params, "GST")
        gsi = _esp_float(params, "GSI")
        if gst is not None and gsi is not None:
            values = gst + gsi * np.arange(size, dtype=np.float64)
        else:
            lower = _esp_float(params, "XXLB")
            width = _esp_float(params, "XXWI")
            if lower is not None and width is not None:
                if size == 1:
                    values = np.asarray([lower], dtype=np.float64)
                else:
                    values = lower + width * np.arange(size, dtype=np.float64) / (size - 1)
            else:
                start = _esp_float(params, "XMIN")
                span = _esp_float(params, "XWID")
                if start is None or span is None:
                    raise FormatError(
                        "ESP parameters have no XMIN/XWID, XXLB/XXWI or GST/GSI axis; "
                        "refusing to guess. " + _SUGGESTION,
                        format_name=FORMAT_NAME,
                    )
                if size == 1:
                    values = np.asarray([start], dtype=np.float64)
                else:
                    values = np.linspace(start, start + span, size)
    else:
        start = _esp_float(params, f"{prefix}MIN")
        span = _esp_float(params, f"{prefix}WID")
        if start is None or span is None or size == 1:
            return Axis(np.arange(size, dtype=np.float64), label=prefix.upper())
        values = np.linspace(start, start + span, size)

    values, unit = normalize_axis(values, unit_raw)
    if unit_raw:
        metadata[f"esp.{prefix.lower()}.unit_original"] = unit_raw
    return Axis(values, unit=unit, label=prefix.upper())


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def _as_int(value: object, key: str) -> int:
    try:
        return int(float(str(value).split()[0]))
    except (TypeError, ValueError, IndexError) as exc:
        raise FormatError(
            f"BES3T key {key} is not an integer: {value!r}",
            format_name=FORMAT_NAME,
        ) from exc


def _as_float(value: object, key: str) -> float:
    try:
        return float(str(value).split()[0])
    except (TypeError, ValueError, IndexError) as exc:
        raise FormatError(
            f"BES3T key {key} is not a number: {value!r}",
            format_name=FORMAT_NAME,
        ) from exc


def _esp_int(params: dict[str, str], *keys: str) -> int | None:
    for key in keys:
        value = _esp_float(params, key)
        if value is not None:
            return int(value)
    return None


def _esp_float(params: dict[str, str], key: str) -> float | None:
    raw = params.get(key)
    if raw is None or not raw:
        return None
    try:
        return float(raw.split()[0].strip('"'))
    except (TypeError, ValueError):
        return None


def normalize_axis(values: np.ndarray, raw_unit: str) -> tuple[np.ndarray, str | None]:
    """Normalise a vendor axis unit to our canonical spelling.

    Magnetic fields become millitesla and time becomes seconds; other units are
    kept with a canonical case. Unknown units are preserved verbatim, never
    guessed.
    """
    unit = raw_unit.strip()
    if not unit:
        return values, None
    token = unit.upper()
    if token in FIELD_TO_MT:
        return values * FIELD_TO_MT[token], "mT"
    if token in TIME_TO_S:
        return values * TIME_TO_S[token], "s"
    if token in PASSTHROUGH_UNITS:
        return values, PASSTHROUGH_UNITS[token]
    return values, unit
