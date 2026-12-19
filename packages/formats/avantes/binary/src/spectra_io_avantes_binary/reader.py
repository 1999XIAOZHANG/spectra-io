"""Read the Avantes binary acquisitions.

Two generations of the native AvaSoft record are decoded:

* the AvaSoft 6/7 legacy layout, a 400 byte header of little endian float32
  values followed by the acquisition payload;
* the AvaSoft 8 container, whose ``AVS82`` / ``AVS84`` signature is followed by
  one or more subfiles with four float32 payload vectors each.

Processed modes expose the vendor formula ``(scope - dark) / (white - dark)``
as transmittance or reflectance in percent, and its negative decimal logarithm
as absorbance. Raw modes keep the single stored channel.
"""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_BACKGROUND,
    ROLE_REFERENCE,
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    AVS8_COUNT_OFFSET,
    AVS8_EXPECTED_MODES,
    AVS8_LENGTH_OFFSET,
    AVS8_MIN_PAYLOAD_VECTORS,
    AVS8_MIN_SUBFILE_BYTES,
    AVS8_MODE_OFFSET,
    AVS8_MODES,
    AVS8_PAYLOAD_LANES,
    AVS8_PAYLOAD_OFFSET,
    AVS8_PAYLOAD_VECTORS,
    AVS8_START_PIXEL_OFFSET,
    AVS8_STOP_PIXEL_OFFSET,
    AVS8_TRAILER_BYTES,
    AVS8_UNRESOLVED_FIELDS,
    LEGACY_COEFFICIENTS_OFFSET,
    LEGACY_FIRST_PIXEL_OFFSET,
    LEGACY_HEADER_BYTES,
    LEGACY_LAST_PIXEL_OFFSET,
    LEGACY_LAYOUT_PROCESSED,
    LEGACY_LAYOUT_RAW,
    LEGACY_LAYOUT_SINGLE,
    LEGACY_MEASURE_MODE_OFFSET,
    LEGACY_MODES,
    LEGACY_PROCESSED_CHANNELS,
    LEGACY_UNRESOLVED_FIELDS,
    LEGACY_VERSION_ID,
    LEGACY_VERSION_OFFSET,
    MAGIC,
    MODE_UNITS,
    PROCESSED_MODES,
)

#: Name of the primary signal per mode.
PRIMARY_NAMES = {
    "absorbance": "absorbance",
    "transmittance": "transmittance",
    "reflectance": "reflectance",
    "irradiance": "irradiance",
    "raw_scope": "scope",
    "dark_reference": "dark_reference",
    "white_reference": "white_reference",
}

#: Role of the primary signal per mode.
PRIMARY_ROLES = {
    "absorbance": ROLE_SAMPLE,
    "transmittance": ROLE_SAMPLE,
    "reflectance": ROLE_SAMPLE,
    "irradiance": ROLE_SAMPLE,
    "raw_scope": ROLE_SAMPLE,
    "dark_reference": ROLE_BACKGROUND,
    "white_reference": ROLE_REFERENCE,
}


def read_avantes_binary(path: Path | str) -> Dataset:
    """Read an Avantes binary acquisition into a Dataset."""
    path = Path(path)
    data = path.read_bytes()
    if data[: len(MAGIC[0])] in MAGIC:
        return _read_avasoft8(path, data)
    return _read_legacy(path, data)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is an Avantes binary record.

    The AvaSoft 8 signature is checked first; the legacy layout has no string
    signature, so its fixed header fields are validated and the extension has
    to be one that only the legacy reader writes.
    """
    if head[: len(MAGIC[0])] in MAGIC:
        return True
    lowered = suffix.lower()
    if lowered not in LEGACY_MODES or len(head) < LEGACY_HEADER_BYTES:
        return False
    version = struct.unpack_from("<f", head, LEGACY_VERSION_OFFSET)[0]
    if abs(version - LEGACY_VERSION_ID) > 0.01:
        return False
    first = struct.unpack_from("<f", head, LEGACY_FIRST_PIXEL_OFFSET)[0]
    last = struct.unpack_from("<f", head, LEGACY_LAST_PIXEL_OFFSET)[0]
    coefficient = struct.unpack_from("<f", head, LEGACY_COEFFICIENTS_OFFSET)[0]
    return bool(
        np.isfinite(first)
        and np.isfinite(last)
        and np.isfinite(coefficient)
        and 0.0 <= first <= last < 100_000.0
    )


def _read_legacy(path: Path, data: bytes) -> Dataset:
    """Decode the AvaSoft 6/7 legacy record."""
    if len(data) < LEGACY_HEADER_BYTES:
        raise FormatError(
            f"the Avantes record is shorter than its {LEGACY_HEADER_BYTES} byte header",
            offset=len(data),
            format_name="avantes-binary",
        )
    version = struct.unpack_from("<f", data, LEGACY_VERSION_OFFSET)[0]
    if abs(version - LEGACY_VERSION_ID) > 0.01:
        raise FormatError(
            f"unexpected legacy version id {version!r}",
            offset=LEGACY_VERSION_OFFSET,
            format_name="avantes-binary",
        )
    coefficients = struct.unpack_from("<5f", data, LEGACY_COEFFICIENTS_OFFSET)
    first = int(round(struct.unpack_from("<f", data, LEGACY_FIRST_PIXEL_OFFSET)[0]))
    last = int(round(struct.unpack_from("<f", data, LEGACY_LAST_PIXEL_OFFSET)[0]))
    measure_mode = struct.unpack_from("<i", data, LEGACY_MEASURE_MODE_OFFSET)[0]
    if not 0 <= first <= last:
        raise FormatError(
            f"legacy pixel range {first}..{last} is invalid",
            offset=LEGACY_FIRST_PIXEL_OFFSET,
            format_name="avantes-binary",
        )
    points = last - first + 1
    axis = _wavelength_axis(coefficients, first, points)

    suffix = path.suffix.lower()
    mode = LEGACY_MODES.get(suffix, "raw_scope")
    values = np.frombuffer(
        data,
        dtype="<f4",
        count=(len(data) - LEGACY_HEADER_BYTES) // 4,
        offset=LEGACY_HEADER_BYTES,
    ).astype(np.float64)

    metadata = _legacy_metadata(version, coefficients, first, last, measure_mode, points, suffix)
    metadata.update(_unknown_fields(LEGACY_UNRESOLVED_FIELDS))
    signals: list[Signal] = []
    if mode in PROCESSED_MODES:
        needed = points * LEGACY_PROCESSED_CHANNELS
        if values.size >= needed:
            channels = values[:needed].reshape(points, LEGACY_PROCESSED_CHANNELS)
            normalized = _processed(channels[:, 0], channels[:, 1], channels[:, 2], mode)
            signals.append(_signal(axis, normalized, PRIMARY_NAMES[mode], PRIMARY_ROLES[mode]))
            signals.append(_signal(axis, channels[:, 0], "scope", ROLE_SAMPLE))
            signals.append(_signal(axis, channels[:, 1], "white_reference", ROLE_REFERENCE))
            signals.append(_signal(axis, channels[:, 2], "dark_reference", ROLE_BACKGROUND))
            metadata["avantes.channel_layout"] = LEGACY_LAYOUT_PROCESSED
            metadata["avantes.trailing_values"] = int(values.size - needed)
        elif values.size == points:
            signals.append(_signal(axis, values, PRIMARY_NAMES[mode], PRIMARY_ROLES[mode]))
            metadata["avantes.channel_layout"] = LEGACY_LAYOUT_SINGLE
            metadata["avantes.missing_channels"] = ["white_reference", "dark_reference"]
        elif values.size < points:
            raise FormatError(
                f"the legacy processed payload holds {values.size} values, {points} expected",
                offset=LEGACY_HEADER_BYTES,
                format_name="avantes-binary",
            )
        else:
            raise FormatError(
                f"the legacy processed payload holds {values.size} values, which is neither "
                f"a single channel ({points}) nor three interleaved channels ({needed})",
                offset=LEGACY_HEADER_BYTES,
                format_name="avantes-binary",
            )
    else:
        if values.size < points:
            raise FormatError(
                f"the legacy raw payload holds {values.size} values, {points} expected",
                offset=LEGACY_HEADER_BYTES,
                format_name="avantes-binary",
            )
        channel = values[:points]
        signals.append(_signal(axis, channel, PRIMARY_NAMES[mode], PRIMARY_ROLES[mode]))
        metadata["avantes.trailing_values"] = int(values.size - points)
        metadata["avantes.single_channel_mode"] = mode
        metadata["avantes.channel_layout"] = LEGACY_LAYOUT_RAW

    axis, signals, reversed_axis = _ascending(axis, signals)
    metadata["x.reversed"] = reversed_axis
    metadata["x.unit"] = "nm"
    metadata["avantes.mode"] = mode
    if mode in MODE_UNITS:
        metadata["y.unit"] = MODE_UNITS[mode]

    return Dataset.from_signals(
        signals,
        metadata=metadata,
        provenance=Provenance(
            format_name="avantes-binary",
            producer="Avantes AvaSoft",
            source_path=str(path),
            notes=("AvaSoft 6/7 legacy binary",),
        ),
    )


def _read_avasoft8(path: Path, data: bytes) -> Dataset:
    """Decode the AvaSoft 8 container."""
    if len(data) < AVS8_MIN_SUBFILE_BYTES:
        raise FormatError(
            "the AvaSoft 8 file is shorter than its first subfile header",
            offset=len(data),
            format_name="avantes-binary",
        )
    magic = data[:5].decode("ascii", errors="replace")
    count = data[AVS8_COUNT_OFFSET]
    if count == 0:
        raise FormatError(
            "the AvaSoft 8 header declares zero subfiles",
            offset=AVS8_COUNT_OFFSET,
            format_name="avantes-binary",
        )

    suffix = path.suffix.lower()
    expected = AVS8_EXPECTED_MODES.get(suffix)
    metadata = Metadata()
    metadata["avantes.magic"] = magic
    metadata["avantes.subfiles"] = int(count)

    subfiles: list[dict] = []
    offset = AVS8_COUNT_OFFSET + 1
    for index in range(count):
        if offset + AVS8_MIN_SUBFILE_BYTES > len(data):
            raise FormatError(
                f"AvaSoft 8 subfile {index} header runs past the end of the file",
                offset=offset,
                format_name="avantes-binary",
            )
        length = struct.unpack_from("<I", data, offset + AVS8_LENGTH_OFFSET)[0]
        end = offset + length + AVS8_TRAILER_BYTES
        if end > len(data):
            raise FormatError(
                f"AvaSoft 8 subfile {index} declares {length} bytes, which runs past the file",
                offset=offset,
                format_name="avantes-binary",
            )
        mode_byte = data[offset + AVS8_MODE_OFFSET]
        first = struct.unpack_from("<H", data, offset + AVS8_START_PIXEL_OFFSET)[0]
        last = struct.unpack_from("<H", data, offset + AVS8_STOP_PIXEL_OFFSET)[0]
        if last < first:
            raise FormatError(
                f"AvaSoft 8 subfile {index} stops before it starts",
                offset=offset + AVS8_STOP_PIXEL_OFFSET,
                format_name="avantes-binary",
            )
        points = last - first + 1
        payload = offset + AVS8_PAYLOAD_OFFSET
        vector_bytes = points * 4
        available = end - payload
        if available < AVS8_MIN_PAYLOAD_VECTORS * vector_bytes:
            raise FormatError(
                f"AvaSoft 8 subfile {index} carries {max(available, 0) // vector_bytes} "
                f"payload vectors, at least {AVS8_MIN_PAYLOAD_VECTORS} (x, scope) are needed",
                offset=payload,
                format_name="avantes-binary",
            )
        lanes = min(available // vector_bytes, AVS8_PAYLOAD_VECTORS)
        mode = AVS8_MODES.get(int(mode_byte), "raw_scope")
        if mode in PROCESSED_MODES and lanes < AVS8_PAYLOAD_VECTORS:
            raise FormatError(
                f"AvaSoft 8 subfile {index} is {mode} but carries only {lanes} payload "
                f"vectors, {AVS8_PAYLOAD_VECTORS} (x, scope, dark, reference) are needed",
                offset=payload,
                format_name="avantes-binary",
            )
        vectors: list[np.ndarray | None] = [
            np.frombuffer(
                data, dtype="<f4", count=points, offset=payload + lane * vector_bytes
            ).astype(np.float64)
            for lane in range(lanes)
        ]
        vectors.extend([None] * (AVS8_PAYLOAD_VECTORS - lanes))
        subfiles.append(
            {
                "index": index,
                "mode": mode,
                "mode_byte": int(mode_byte),
                "first_pixel": first,
                "last_pixel": last,
                "lanes": lanes,
                "missing": [
                    AVS8_PAYLOAD_LANES[lane] for lane in range(lanes, AVS8_PAYLOAD_VECTORS)
                ],
                "x": vectors[0],
                "scope": vectors[1],
                "dark": vectors[2],
                "reference": vectors[3],
            }
        )
        offset = end

    metadata["avantes.modes"] = [subfile["mode"] for subfile in subfiles]
    metadata["avantes.mode"] = subfiles[0]["mode"]
    metadata["avantes.first_pixel"] = subfiles[0]["first_pixel"]
    metadata["avantes.last_pixel"] = subfiles[0]["last_pixel"]
    metadata["avantes.payload_vectors"] = [subfile["lanes"] for subfile in subfiles]
    if any(subfile["missing"] for subfile in subfiles):
        metadata["avantes.missing_payload_vectors"] = [
            subfile["missing"] for subfile in subfiles
        ]
    metadata.update(_unknown_fields(AVS8_UNRESOLVED_FIELDS))
    if expected and any(subfile["mode"] != expected for subfile in subfiles):
        metadata["avantes.extension_mode_mismatch"] = {
            "expected": expected,
            "observed": [subfile["mode"] for subfile in subfiles],
        }
    if any(subfile["mode"] == "irradiance" for subfile in subfiles):
        metadata["avantes.irradiance_calibration_not_applied"] = True

    for subfile in subfiles:
        subfile["primary"] = _avasoft8_primary(subfile)
        present = ["primary", "scope"]
        for key in ("dark", "reference"):
            if subfile[key] is not None:
                present.append(key)
        axis, arrays, _ = _ascending_arrays(
            subfile["x"], [subfile[key] for key in present]
        )
        subfile["x"] = axis
        for key, array in zip(present, arrays, strict=True):
            subfile[key] = array

    metadata["x.unit"] = "nm"
    primary_mode = subfiles[0]["mode"]
    if primary_mode in MODE_UNITS:
        metadata["y.unit"] = MODE_UNITS[primary_mode]

    if len(subfiles) == 1:
        subfile = subfiles[0]
        signals = [
            _signal(
                subfile["x"],
                subfile["primary"],
                PRIMARY_NAMES[subfile["mode"]],
                PRIMARY_ROLES[subfile["mode"]],
            )
        ]
        # In a raw subfile the primary is already the scope channel; adding the
        # lane again would duplicate the same name and values.
        if subfile["mode"] != "raw_scope":
            signals.append(_signal(subfile["x"], subfile["scope"], "scope", ROLE_SAMPLE))
        if subfile["dark"] is not None:
            signals.append(
                _signal(subfile["x"], subfile["dark"], "dark_reference", ROLE_BACKGROUND)
            )
        if subfile["reference"] is not None:
            if subfile["mode"] == "irradiance":
                signals.append(
                    _signal(
                        subfile["x"],
                        subfile["reference"],
                        "irradiance_calibration",
                        ROLE_REFERENCE,
                    )
                )
            else:
                signals.append(
                    _signal(
                        subfile["x"], subfile["reference"], "white_reference", ROLE_REFERENCE
                    )
                )
        return Dataset.from_signals(
            signals,
            metadata=metadata,
            provenance=Provenance(
                format_name="avantes-binary",
                producer="Avantes AvaSoft 8",
                source_path=str(path),
                notes=("AvaSoft 8 binary container",),
            ),
        )

    shortest = min(subfile["primary"].size for subfile in subfiles)
    if len({subfile["primary"].size for subfile in subfiles}) > 1:
        metadata["avantes.truncated_to_points"] = shortest
    axis = subfiles[0]["x"][:shortest]
    stacked = np.column_stack([subfile["primary"][:shortest] for subfile in subfiles])
    series = Axis(
        np.arange(len(subfiles), dtype=np.float64),
        label="subfile",
    )
    signal = Signal(
        values=stacked,
        dims=("x", "series"),
        coords={
            "x": Axis(axis, unit="nm", label="wavelength"),
            "series": series,
        },
        role=ROLE_SAMPLE,
        name=PRIMARY_NAMES[primary_mode],
    )
    metadata["avantes.stacked_signal"] = PRIMARY_NAMES[primary_mode]
    return Dataset.from_signals(
        [signal],
        metadata=metadata,
        provenance=Provenance(
            format_name="avantes-binary",
            producer="Avantes AvaSoft 8",
            source_path=str(path),
            notes=("AvaSoft 8 binary container", f"{len(subfiles)} subfiles stacked"),
        ),
    )


def _avasoft8_primary(subfile: dict) -> np.ndarray:
    """The primary channel of one AvaSoft 8 subfile."""
    mode = subfile["mode"]
    if mode in PROCESSED_MODES:
        return _processed(subfile["scope"], subfile["reference"], subfile["dark"], mode)
    return subfile["scope"].copy()


def _unknown_fields(unresolved: dict[str, str]) -> Metadata:
    """Record known-but-unlocated fields as explicitly unknown.

    A missing value must never look like a measured zero, so each field gets an
    explicit ``None`` and the reason is stored next to it.
    """
    metadata = Metadata()
    for field in unresolved:
        metadata[f"avantes.{field}"] = None
    metadata["avantes.unresolved_fields"] = dict(unresolved)
    return metadata


def _legacy_metadata(
    version: float,
    coefficients: tuple,
    first: int,
    last: int,
    measure_mode: int,
    points: int,
    suffix: str,
) -> Metadata:
    metadata = Metadata()
    metadata["avantes.version_id"] = float(version)
    metadata["avantes.wavelength_coefficients"] = [float(value) for value in coefficients]
    metadata["avantes.first_pixel"] = first
    metadata["avantes.last_pixel"] = last
    metadata["avantes.measure_mode_word"] = measure_mode
    metadata["avantes.points"] = points
    metadata["avantes.source_suffix"] = suffix
    return metadata


def _wavelength_axis(coefficients: tuple, first_pixel: int, points: int) -> np.ndarray:
    """Evaluate the a0..a4 polynomial for the pixel range."""
    a0, a1, a2, a3, a4 = (float(value) for value in coefficients)
    pixels = np.arange(first_pixel, first_pixel + points, dtype=np.float64)
    return a0 + a1 * pixels + a2 * pixels**2 + a3 * pixels**3 + a4 * pixels**4


def _processed(scope: np.ndarray, white: np.ndarray, dark: np.ndarray, mode: str) -> np.ndarray:
    """The vendor processed formula, in percent or absorbance."""
    denominator = white - dark
    ratio = np.divide(
        scope - dark,
        denominator,
        out=np.full(scope.shape, np.nan, dtype=np.float64),
        where=denominator != 0,
    )
    if mode == "absorbance":
        return -np.log10(np.clip(ratio, 1e-12, None))
    return ratio * 100.0


def _signal(axis: np.ndarray, values: np.ndarray, name: str, role: str) -> Signal:
    return Signal(
        values=values,
        dims=("x",),
        coords={"x": Axis(axis, unit="nm", label="wavelength")},
        role=role,
        name=name,
    )


def _ascending_arrays(
    axis: np.ndarray, arrays: list[np.ndarray]
) -> tuple[np.ndarray, list[np.ndarray], bool]:
    """Put a descending axis and its arrays into ascending order."""
    if axis.size > 1 and axis[0] > axis[-1]:
        return axis[::-1].copy(), [array[::-1].copy() for array in arrays], True
    return axis, arrays, False


def _ascending(axis: np.ndarray, signals: list[Signal]) -> tuple[np.ndarray, list[Signal], bool]:
    """Reverse a descending legacy axis and every signal that follows it."""
    if axis.size < 2 or axis[0] <= axis[-1]:
        return axis, signals, False
    flipped = axis[::-1].copy()
    rebuilt = [
        Signal(
            values=signal.values[::-1].copy(),
            dims=signal.dims,
            coords={"x": Axis(flipped, unit="nm", label="wavelength")},
            role=signal.role,
            name=signal.name,
        )
        for signal in signals
    ]
    return flipped, rebuilt, True


__all__ = ["detect", "read_avantes_binary"]
