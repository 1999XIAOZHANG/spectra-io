"""Independent byte builders for the Agilent ChemStation boundary tests.

The 1.2.0 spec (``specs/v1.2-agilent-spec.md``) pins every offset of the
``.ch`` header, so the conformance tests write those bytes themselves with
``struct`` instead of reusing the plugin's own fixture generator. Keeping the
fixtures independent means a wrong offset in the reader cannot hide behind a
matching wrong offset in the generator.

Only the two ``.ch`` bodies are built here. The ``.uv`` value encoding still
carries a ``待核实`` (unit of the segment time), so the ``.uv`` test asks the
plugin's generator for a sample instead of guessing here.
"""

from __future__ import annotations

import struct

#: ``.ch`` header size; the payload starts at this offset.
CH_HEADER_SIZE = 0x1800

#: Largest prefix the viewer/probe hands to a ``detector`` (``HEAD_BYTES``).
PROBE_WINDOW = 4096

#: Header offsets shared by every ChemStation container (the spec offset table).
#: Note that ``UNITS_OFFSET`` and ``SIGNAL_OFFSET`` are *outside* the probe
#: window (``HEAD_BYTES = 4096`` in ``spectra_io.sniff``), so a detector can
#: only rely on the fields below ``PROBE_WINDOW`` (type, type name, notebook,
#: method, instrument). The fixtures populate those so a corrected detector can
#: still use one vendor field as weak evidence.
TYPE_OFFSET = 0x146
TYPE_NAME_OFFSET = 0x15B
NOTEBOOK_OFFSET = 0x35A
DATE_OFFSET = 0x957
METHOD_OFFSET = 0xA0E
INSTRUMENT_OFFSET = 0xC11
UNITS_OFFSET = 0x104C
SIGNAL_OFFSET = 0x1075
COUNT_OFFSET = 0x116
FIRST_MS_OFFSET = 0x11A
LAST_MS_OFFSET = 0x11E
SCALING_OFFSET = 0x127C


def write_ustring(buffer: bytearray, offset: int, text: str) -> None:
    """Write the ChemStation string encoding: length byte + UTF-16LE units.

    Only the bytes of this string are written. A reader consumes exactly
    ``2 * length`` units, so a shorter replacement string may leave stale
    trailing bytes in place without corrupting the field or its neighbours
    (the type string at ``0x146`` sits only 21 bytes before the type name).
    """
    encoded = text.encode("utf-16-le")
    units = len(encoded) // 2
    if units > 127:
        raise ValueError(f"ChemStation strings cap at 127 units, got {units}")
    buffer[offset] = units
    buffer[offset + 1 : offset + 1 + len(encoded)] = encoded


def _ch_header(
    type_no: str,
    type_name: str,
    units: str,
    signal: str,
    *,
    count: int | None,
    first_ms: float | None,
    last_ms: float | None,
    scaling: float | None,
) -> bytearray:
    buffer = bytearray(CH_HEADER_SIZE)
    write_ustring(buffer, TYPE_OFFSET, type_no)
    write_ustring(buffer, TYPE_NAME_OFFSET, type_name)
    # Vendor fields inside the 4096-byte probe window, so a content detector
    # that cannot reach 0x104C/0x1075 still has weak evidence to score on.
    write_ustring(buffer, NOTEBOOK_OFFSET, "acceptance.notebook")
    write_ustring(buffer, DATE_OFFSET, "19-Dec-2026")
    write_ustring(buffer, METHOD_OFFSET, "ACCEPTANCE.M")
    write_ustring(buffer, INSTRUMENT_OFFSET, "Agilent 1260")
    write_ustring(buffer, UNITS_OFFSET, units)
    write_ustring(buffer, SIGNAL_OFFSET, signal)
    if count is not None:
        struct.pack_into(">I", buffer, COUNT_OFFSET, int(count))
    if first_ms is not None:
        struct.pack_into(">f", buffer, FIRST_MS_OFFSET, float(first_ms))
    if last_ms is not None:
        struct.pack_into(">f", buffer, LAST_MS_OFFSET, float(last_ms))
    if scaling is not None:
        struct.pack_into(">d", buffer, SCALING_OFFSET, float(scaling))
    return buffer


def build_ch_179(
    raw: list[float] | tuple[float, ...],
    *,
    rt_ms: tuple[float, float] = (0.0, 15000.0),
    scaling: float = 1.0,
    type_no: str = "179",
    type_name: str = "LC DATA FILE",
    units: str = "mAU",
    signal: str = "DAD1A, Sig=215.0,16.0 Ref=off",
) -> bytes:
    """A ``.ch`` file whose body is ``len(raw)`` little-endian float64 values."""
    values = [float(value) for value in raw]
    header = _ch_header(
        type_no,
        type_name,
        units,
        signal,
        count=len(values),
        first_ms=rt_ms[0],
        last_ms=rt_ms[1],
        scaling=scaling,
    )
    return bytes(header) + struct.pack(f"<{len(values)}d", *values)


def build_ch_segmented(
    segments: list[list[int]] | tuple[tuple[int, ...], ...],
    *,
    rt_ms: tuple[float, float] = (0.0, 3000.0),
    scaling: float = 1.0,
    type_no: str = "130",
    units: str = "mAU",
    signal: str = "DAD1A, Sig=215.0,16.0 Ref=off",
) -> bytes:
    """A ``.ch`` file with the big-endian, segmented ``0x8000`` delta body.

    Each segment starts with an absolute ``0x8000`` + int32 value; the rest are
    int16 deltas. Tests pass flat segments (all deltas zero), which decode to
    the same numbers whether a reader accumulates from the base or from the
    previous value -- the spec is not explicit about that corner.
    """
    header = _ch_header(
        type_no,
        "LC DATA FILE",
        units,
        signal,
        count=None,
        first_ms=rt_ms[0],
        last_ms=rt_ms[1],
        scaling=scaling,
    )
    body = bytearray()
    for segment in segments:
        values = [int(value) for value in segment]
        if not 1 <= len(values) <= 255:
            raise ValueError("a ChemStation segment holds 1..255 values")
        body += bytes([16, len(values)])
        previous: int | None = None
        for value in values:
            if previous is None:
                body += b"\x80\x00" + struct.pack(">i", value)
            else:
                body += struct.pack(">h", value - previous)
            previous = value
    body += b"\x00\x00"
    return bytes(header) + bytes(body)


def mutate_type_no(data: bytes, type_no: str) -> bytes:
    """Rewrite the ``0x146`` type string (used for 181 / 30 / 8 / 81 cases)."""
    buffer = bytearray(data)
    write_ustring(buffer, TYPE_OFFSET, type_no)
    return bytes(buffer)


def mutate_scaling(data: bytes, scaling: float) -> bytes:
    """Rewrite the ``0x127C`` scaling double (outside the probe window)."""
    buffer = bytearray(data)
    struct.pack_into(">d", buffer, SCALING_OFFSET, float(scaling))
    return bytes(buffer)
