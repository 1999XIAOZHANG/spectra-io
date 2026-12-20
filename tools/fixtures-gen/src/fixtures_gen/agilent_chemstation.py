"""Deterministic synthetic Agilent ChemStation fixtures.

The generators build byte-exact ``.ch``, ``.uv`` and ``.D`` samples:
type 179 (little-endian float64 FID), type 130 (big-endian segmented delta
channel), type 131 (``.uv`` DAD spectra) and a directory that bundles them.
No vendor bytes are copied; every field is written from the public layout.
"""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

CH_HEADER_SIZE = 0x1800
UV_HEADER_SIZE = 0x1000
UV_SEGMENT_HEADER_SIZE = 22

OFFSET_TYPE_NUMBER = 0x146
OFFSET_TYPE_NAME = 0x15B
OFFSET_NOTEBOOK = 0x35A
OFFSET_PARENT = 0x758
OFFSET_DATE = 0x957
OFFSET_MODULE = 0x9BC
OFFSET_LC = 0x9E5
OFFSET_METHOD = 0xA0E
OFFSET_INSTRUMENT = 0xC11
OFFSET_UV_UNITS = 0xC15
OFFSET_UV_CHANNEL = 0xC40
OFFSET_FIRMWARE = 0xEDA
OFFSET_SOFTWARE = 0xE11
OFFSET_UV_VIAL = 0xFD7
OFFSET_UNITS = 0x104C
OFFSET_SIGNAL = 0x1075
OFFSET_UV_FOOTER = 0x104
OFFSET_UV_X_LABELS = 0x116
OFFSET_COUNT = 0x116
OFFSET_FIRST_RT = 0x11A
OFFSET_LAST_RT = 0x11E
OFFSET_SCALING = 0x127C

SEGMENT_LABEL_CH = 16
SEGMENT_LABEL_UV = 67
ABSOLUTE_MARKER = b"\x80\x00"
ABSOLUTE_MARKER_LE = b"\x00\x80"

DEFAULT_UV_LOW = 3800
DEFAULT_UV_HIGH = 8000
DEFAULT_UV_STEP = 40
#: Segment stamps of the captured ChemStation DAD sample, in milliseconds:
#: first scan 0.002 min, middle 6.478667 min, last 12.955333 min. The layout
#: shape (three segments) is synthetic; only the timing was cross-checked
#: against a same-instrument CSV export.
SAMPLE_UV_TIMES_MS = (120, 388_720, 777_320)


def _write_header_field(buf: bytearray, offset: int, text: str) -> None:
    """Write a length-prefixed UTF-16LE field, the ChemStation string layout."""
    encoded = text.encode("utf-16-le")
    units = len(encoded) // 2
    if not 1 <= units <= 127:
        raise ValueError(f"field {text!r} has {units} UTF-16 code units, expected 1..127")
    end = offset + 1 + len(encoded)
    if end > len(buf):
        raise ValueError(f"field {text!r} ends at 0x{end:X}, buffer is 0x{len(buf):X}")
    buf[offset] = units
    buf[offset + 1 : end] = encoded


def fid_values(count: int = 16) -> np.ndarray:
    """A deterministic Gaussian-shaped FID trace."""
    x = np.linspace(-2.0, 2.0, count)
    return np.round(100.0 * np.exp(-(x**2)), 6)


def segmented_values() -> list[int]:
    """Values that exercise delta jumps, absolute bases and a sign change."""
    return [0, 10, 33_000, 32_990, -5, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000]


def uv_wavelengths(
    low: int = DEFAULT_UV_LOW,
    high: int = DEFAULT_UV_HIGH,
    step: int = DEFAULT_UV_STEP,
) -> np.ndarray:
    """The wavelength axis in nanometres for a ``.uv`` segment."""
    count = (high - low) // step + 1
    return (low + step * np.arange(count, dtype=np.float64)) / 20.0


def uv_times_minutes(times: tuple[int, ...] = SAMPLE_UV_TIMES_MS) -> np.ndarray:
    """The ``series`` axis in minutes for ``.uv`` segment stamps in milliseconds."""
    return np.asarray(times, dtype=np.float64) / 60_000.0


def uv_values(index: int, wavelengths: np.ndarray | None = None) -> list[int]:
    """A deterministic Gaussian absorbance band for one retention time."""
    if wavelengths is None:
        wavelengths = uv_wavelengths()
    centre = 250.0 + 40.0 * index
    values = 1000.0 * np.exp(-0.5 * ((wavelengths - centre) / 25.0) ** 2)
    return [int(value) for value in np.rint(values)]


def _encode_values(
    out: bytearray,
    values: list[int],
    previous: int | None,
    *,
    little_endian: bool = False,
) -> int:
    """Append delta-encoded values and return the last base value."""
    marker = ABSOLUTE_MARKER_LE if little_endian else ABSOLUTE_MARKER
    int32 = "<i" if little_endian else ">i"
    int16 = "<h" if little_endian else ">h"
    for raw in values:
        value = int(raw)
        if previous is None or abs(value - previous) > 32_767:
            out += marker + struct.pack(int32, value)
        else:
            out += struct.pack(int16, value - previous)
        previous = value
    return previous


def build_ch_fid_179(
    *,
    count: int = 16,
    scaling: float = 1.0,
    values: np.ndarray | list[float] | None = None,
    first_ms: float = 0.0,
    last_ms: float = 900_000.0,
) -> bytes:
    """Build a type 179 ``.ch`` file with a little-endian float64 body."""
    if values is None:
        values = fid_values(count)
    else:
        values = np.asarray(values, dtype=np.float64)
    count = int(np.asarray(values).size)

    header = bytearray(CH_HEADER_SIZE)
    _write_header_field(header, OFFSET_TYPE_NUMBER, "179")
    _write_header_field(header, OFFSET_TYPE_NAME, "LC DATA FILE")
    _write_header_field(header, OFFSET_NOTEBOOK, "Synthetic notebook")
    _write_header_field(header, OFFSET_PARENT, "C:\\Chem32\\Data")
    _write_header_field(header, OFFSET_DATE, "2026-12-19")
    _write_header_field(header, OFFSET_MODULE, "GCI")
    _write_header_field(header, OFFSET_LC, "LC")
    _write_header_field(header, OFFSET_METHOD, "SYNTH.M")
    _write_header_field(header, OFFSET_INSTRUMENT, "1100 Series")
    _write_header_field(header, OFFSET_FIRMWARE, "Rev. B.04.03 [16] C")
    _write_header_field(header, OFFSET_SOFTWARE, "B.07.01 [0005]")
    _write_header_field(header, OFFSET_UNITS, "pA")
    _write_header_field(header, OFFSET_SIGNAL, "FID1A")
    struct.pack_into(">I", header, OFFSET_COUNT, count)
    struct.pack_into(">f", header, OFFSET_FIRST_RT, first_ms)
    struct.pack_into(">f", header, OFFSET_LAST_RT, last_ms)
    struct.pack_into(">d", header, OFFSET_SCALING, scaling)

    body = np.asarray(values, dtype="<f8").tobytes()
    return bytes(header) + body


def build_ch_uv_130(
    *,
    values: list[int] | None = None,
    scaling: float = 1.0,
    first_ms: int = 0,
    last_ms: int | None = None,
    batch: int = 5,
) -> bytes:
    """Build a type 130 ``.ch`` file with big-endian segmented delta values."""
    values = segmented_values() if values is None else [int(value) for value in values]
    if not values:
        raise ValueError("a segmented .ch fixture needs at least one value")
    if last_ms is None:
        last_ms = (len(values) - 1) * 60_000
    if not 1 <= batch <= 255:
        raise ValueError("batch must fit in one byte and be at least 1")

    header = bytearray(CH_HEADER_SIZE)
    _write_header_field(header, OFFSET_TYPE_NUMBER, "130")
    _write_header_field(header, OFFSET_TYPE_NAME, "LC DATA FILE")
    _write_header_field(header, OFFSET_NOTEBOOK, "Synthetic notebook")
    _write_header_field(header, OFFSET_PARENT, "C:\\Chem32\\Data")
    _write_header_field(header, OFFSET_DATE, "2026-12-19")
    _write_header_field(header, OFFSET_MODULE, "GCI")
    _write_header_field(header, OFFSET_LC, "LC")
    _write_header_field(header, OFFSET_METHOD, "SYNTH.M")
    _write_header_field(header, OFFSET_INSTRUMENT, "1100 Series")
    _write_header_field(header, OFFSET_FIRMWARE, "Rev. B.04.03 [16] C")
    _write_header_field(header, OFFSET_SOFTWARE, "B.07.01 [0005]")
    _write_header_field(header, OFFSET_UNITS, "mAU")
    _write_header_field(header, OFFSET_SIGNAL, "DAD1A, Sig=215.0,16.0 Ref=off")
    struct.pack_into(">I", header, OFFSET_FIRST_RT, int(first_ms))
    struct.pack_into(">I", header, OFFSET_LAST_RT, int(last_ms))
    struct.pack_into(">d", header, OFFSET_SCALING, scaling)

    body = bytearray()
    previous: int | None = None
    for start in range(0, len(values), batch):
        chunk = values[start : start + batch]
        body.append(SEGMENT_LABEL_CH)
        body.append(len(chunk))
        previous = _encode_values(body, chunk, previous)
    body += b"\x00\x00"
    return bytes(header) + bytes(body)


def build_uv_131(
    *,
    times: tuple[int, ...] = SAMPLE_UV_TIMES_MS,
    low: int = DEFAULT_UV_LOW,
    high: int = DEFAULT_UV_HIGH,
    step: int = DEFAULT_UV_STEP,
    spectra: list[list[int]] | None = None,
    footer_offset: int = 0,
) -> bytes:
    """Build a type 131 ``.uv`` file with one segment per retention time.

    ``times`` are the raw millisecond stamps stored in each segment header. The
    default is the three-segment captured-sample timing.
    """
    if step <= 0 or high < low or (high - low) % step:
        raise ValueError("the wavelength grid must have a positive step that divides the range")
    wavelengths = (low + step * np.arange((high - low) // step + 1)) / 20.0
    if spectra is None:
        spectra = [uv_values(index, wavelengths) for index in range(len(times))]
    if len(spectra) != len(times):
        raise ValueError("provide one spectrum per retention time")

    header = bytearray(UV_HEADER_SIZE)
    _write_header_field(header, OFFSET_TYPE_NUMBER, "131")
    _write_header_field(header, OFFSET_TYPE_NAME, "LC DATA FILE")
    _write_header_field(header, OFFSET_MODULE, "DAD1")
    _write_header_field(header, OFFSET_METHOD, "SYNTH.M")
    _write_header_field(header, OFFSET_SOFTWARE, "B.07.01 [0005]")
    _write_header_field(header, OFFSET_UV_UNITS, "mAU")
    _write_header_field(header, OFFSET_UV_CHANNEL, "DAD1I, DAD: Spectrum")
    _write_header_field(header, OFFSET_UV_VIAL, "1")
    struct.pack_into(">I", header, OFFSET_UV_FOOTER, footer_offset)
    struct.pack_into(">I", header, OFFSET_UV_X_LABELS, len(times))

    body = bytearray()
    for time_raw, values in zip(times, spectra, strict=False):
        segment = bytearray()
        segment += struct.pack("<H", SEGMENT_LABEL_UV)
        segment += b"\x00\x00"  # seg_len placeholder
        segment += struct.pack("<i", int(time_raw))
        segment += struct.pack("<HHH", low, high, step)
        segment += b"\x00" * 8
        _encode_values(segment, [int(value) for value in values], None, little_endian=True)
        struct.pack_into("<H", segment, 2, len(segment))
        body += segment
    body += b"\x00\x00\x00\x00"
    return bytes(header) + bytes(body)


def build_chemstation_directory(root: Path | str, *, with_uv: bool = True) -> Path:
    """Create a ``.D``-style directory with two ``.ch`` channels and a ``.uv``."""
    folder = Path(root)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "DAD1A.ch").write_bytes(build_ch_uv_130())
    (folder / "FID1A.ch").write_bytes(build_ch_fid_179())
    if with_uv:
        (folder / "DAD1.uv").write_bytes(build_uv_131())
    (folder / "sample_info.txt").write_text("synthetic ChemStation directory\n", encoding="utf-8")
    return folder


def generate_agilent_chemstation(path: Path | str) -> None:
    """Write the default fixture (a type 179 ``.ch`` file) to ``path``."""
    Path(path).write_bytes(build_ch_fid_179())


def generate_ch_fid_179(path: Path | str) -> None:
    Path(path).write_bytes(build_ch_fid_179())


def generate_ch_uv_130(path: Path | str) -> None:
    Path(path).write_bytes(build_ch_uv_130())


def generate_uv_131(path: Path | str) -> None:
    Path(path).write_bytes(build_uv_131())


def generate_directory_d(path: Path | str) -> None:
    build_chemstation_directory(path)
