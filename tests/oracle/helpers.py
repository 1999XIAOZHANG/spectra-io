"""Helpers shared by the oracle tests.

The builders take the committed synthetic fixtures and repair only the details
that make them non-canonical, so an external reader can parse them. They never
change a reader or a committed fixture; each repair is documented in
``docs/testing/oracle-report.md``.
"""

from __future__ import annotations

import struct
import zlib

import numpy as np
from fixtures_gen.matlab import build_mat_v7
from fixtures_gen.matlab import build_rdata as _build_rdata

#: Byte offset of the integration-time field inside the 481 byte ASD header.
ASD_INTEGRATION_OFFSET = 3 + 387
#: A real ASD integration time (IT_ms_e requires 8, 17, 34, 68, ...).
ASD_INTEGRATION_MS = 17
#: Calibration headers use the same enumeration.
ASD_CALIBRATION_INTEGRATION_MS = 1088
#: VB6 booleans store true as -1, not as 1.
ASD_REFERENCE_FLAG_TRUE = -1


def assert_close(label: str, actual: object, expected: object, *, atol: float = 1e-12) -> None:
    """Assert that a reader output and an oracle value agree numerically."""
    left = np.asarray(actual, dtype=np.float64)
    right = np.asarray(expected, dtype=np.float64)
    assert left.shape == right.shape, f"{label}: shape {left.shape} != oracle {right.shape}"
    assert np.allclose(left, right, rtol=0.0, atol=atol), f"{label}: values differ from oracle"


def canonical_mat_v7(points: int = 8, series: int = 2) -> bytes:
    """Turn the repo's v7 fixture into a canonical MATLAB v7 file.

    Two details differ from what MATLAB writes: the header version is ``0x0200``
    (which means v7.3/HDF5) and miCOMPRESSED elements do not include their
    zero padding in the declared size, so readers compute a misaligned next
    element. Both are fixed here without touching the generator.
    """
    raw = bytearray(build_mat_v7(points=points, series=series))
    raw[124:126] = struct.pack("<H", 0x0100)
    out = bytearray(raw[:128])
    position = 128
    while position + 8 <= len(raw):
        data_type, size = struct.unpack_from("<II", raw, position)
        data = bytes(raw[position + 8 : position + 8 + size])
        position += 8 + ((size + 7) // 8) * 8
        if data_type != 15:
            out += struct.pack("<II", data_type, size) + data
            continue
        compressed = zlib.compress(zlib.decompress(data))
        padding = (-len(compressed)) % 8
        out += struct.pack("<II", data_type, len(compressed) + padding)
        out += compressed + b"\x00" * padding
    return bytes(out)


def canonical_rdata(raw: bytes | None = None, *, points: int = 8, series: int = 2) -> bytes:
    """Add the 12 byte version block that R writes after ``RDX2\\nX\\n``.

    The repo fixture jumps straight from the magic string to the serialized
    pairlist, so R and the MIT ``rdata`` parser read 1026 (the pairlist tag)
    as the format version and reject the file.
    """
    source = raw if raw is not None else _build_rdata(points=points, series=series)
    magic = b"RDX2\nX\n"
    assert source.startswith(magic)
    versions = struct.pack(">iii", 2, 0x040301, 0x030500)  # format 2, R 4.3.1, min 3.5.0
    return magic + versions + source[len(magic) :]


def _patch_asd_fields(buffer: bytearray, *, channels: int, version: int) -> bytearray:
    struct.pack_into("<L", buffer, ASD_INTEGRATION_OFFSET, ASD_INTEGRATION_MS)
    if version >= 2:
        flag_offset = 484 + channels * 8
        struct.pack_into("<h", buffer, flag_offset, ASD_REFERENCE_FLAG_TRUE)
    calibration_name = buffer.find(b"ABS")
    if calibration_name >= 0:
        struct.pack_into("<i", buffer, calibration_name + 20, ASD_CALIBRATION_INTEGRATION_MS)
    return buffer


def asd_for_oracle(raw: bytes, *, channels: int = 16, version: int = 7) -> bytes:
    """Make a repo ASD fixture acceptable to pyASDReader.

    Only three header values are corrected: the integration time (16 is not a
    hardware value), the VB6 reference flag (1 instead of -1) and the
    calibration integration time (1000 instead of a valid IT_ms_e value).
    """
    return bytes(_patch_asd_fields(bytearray(raw), channels=channels, version=version))


def asd_with_canonical_classifier(raw: bytes, *, channels: int = 16, version: int = 7) -> bytes:
    """Drop one classifier string so the block has the 20 strings pyASDReader expects.

    spectra-io's ``CLASSIFIER_FIELDS`` is 21; the vendor layout read by
    pyASDReader has 20, which shifts the calibration block by two bytes. This
    builder reproduces the vendor layout without touching the reader.
    """
    buffer = _patch_asd_fields(bytearray(raw), channels=channels, version=version)
    classifier_start = 484 + channels * 8
    if version >= 2:
        description_length = struct.unpack_from("<h", buffer, classifier_start + 18)[0]
        classifier_start += 2 + 16 + 2 + description_length + channels * 8
    empty_bstr = 2
    del buffer[classifier_start + 2 + 20 * empty_bstr : classifier_start + 2 + 21 * empty_bstr]
    return bytes(buffer)
