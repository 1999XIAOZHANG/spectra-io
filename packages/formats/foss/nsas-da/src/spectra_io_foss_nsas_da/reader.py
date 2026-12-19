"""Read FOSS NSAS / Rapitec ``.DA`` spectra and their optional ``.CN`` references.

There is no global header: the file is a sequence of fixed size records, each
with a 128 byte header, ``points`` little endian float32 values and alignment
padding. The companion ``.CN`` file of the same basename holds the constituent
reference values, one 128 byte row per record.
"""

from __future__ import annotations

import struct
from datetime import datetime
from pathlib import Path

import numpy as np
from spectra_io import Dataset, FormatError, Metadata, Provenance

from .constants import (
    CN_EXTENSION,
    CN_HEADER_BYTES,
    CN_NAME_BYTES,
    CN_ROW_BYTES,
    CN_SLOTS,
    EXTENSIONS,
    GEOMETRIES,
    HEADER_BYTES,
    INSTRUMENT_WORDS,
    LENGTH_SAMPLE_ID,
    MAX_CONSTITUENTS,
    OFFSET_ACQUISITION,
    OFFSET_CONSTITUENTS,
    OFFSET_EXTRA_YEAR,
    OFFSET_INSTRUMENT,
    OFFSET_MATH,
    OFFSET_POINTS,
    OFFSET_RECORD_NUMBER,
    OFFSET_SAMPLE_ID,
    OFFSET_SCANS,
    OFFSET_SPECTRUM,
    OFFSET_TIMESTAMP,
    OFFSET_TRANSDUCERS,
    OFFSET_WAVELENGTH_END,
    OFFSET_WAVELENGTH_START,
    REJECTED_GEOMETRIES,
    SUPPORTED_POINT_COUNTS,
    TIMESTAMP_WORDS,
    TRANSDUCER_COUNT,
    record_bytes,
)


def read_nsas_da(path: Path | str) -> Dataset:
    """Read a ``.DA`` record sequence into a Dataset."""
    path = Path(path)
    data = path.read_bytes()
    header = _record_header(data[:HEADER_BYTES])
    points = header["points"]
    stride = record_bytes(points)
    if len(data) % stride:
        raise FormatError(
            f"the file holds {len(data)} bytes, which is not a multiple of the "
            f"{stride} byte record",
            offset=len(data),
            format_name="foss-nsas-da",
        )
    count = len(data) // stride
    if count == 0:
        raise FormatError("the .DA file holds no record", format_name="foss-nsas-da")

    start = header["wavelength_start"]
    end = header["wavelength_end"]
    step = (end - start) / points
    axis = start + step * np.arange(points, dtype=np.float64)

    spectra: list[np.ndarray] = []
    records: list[dict] = []
    for index in range(count):
        offset = index * stride
        record = _record_header(data[offset : offset + HEADER_BYTES])
        if record["points"] != points:
            raise FormatError(
                f"record {index} holds {record['points']} points, record 0 holds {points}",
                offset=offset + OFFSET_POINTS,
                format_name="foss-nsas-da",
            )
        if record["constituents"] != header["constituents"]:
            raise FormatError(
                f"record {index} declares a different constituent count",
                offset=offset + OFFSET_CONSTITUENTS,
                format_name="foss-nsas-da",
            )
        values = np.frombuffer(
            data, dtype="<f4", count=points, offset=offset + OFFSET_SPECTRUM
        ).astype(np.float64)
        if not np.all(np.isfinite(values)):
            raise FormatError(
                f"record {index} holds a non-finite spectral value",
                offset=offset + OFFSET_SPECTRUM,
                format_name="foss-nsas-da",
            )
        spectra.append(values)
        records.append(record)

    matrix = np.column_stack(spectra)
    y = matrix[:, 0] if matrix.shape[1] == 1 else matrix

    metadata = Metadata()
    metadata["foss_nsas_da.points"] = points
    metadata["foss_nsas_da.records"] = count
    metadata["foss_nsas_da.geometry"] = f"{start}-{end}/{points}"
    metadata["foss_nsas_da.geometry_supported"] = True
    metadata["foss_nsas_da.supported_point_counts"] = list(SUPPORTED_POINT_COUNTS)
    metadata["foss_nsas_da.rejected_point_counts"] = sorted(REJECTED_GEOMETRIES)
    metadata["foss_nsas_da.instrument_word"] = header["instrument"]
    metadata["foss_nsas_da.constituents"] = header["constituents"]
    metadata["foss_nsas_da.sample_ids"] = [record["sample_id"] for record in records]
    metadata["foss_nsas_da.record_numbers"] = [record["record_number"] for record in records]
    metadata["foss_nsas_da.scans"] = [record["scans"] for record in records]
    metadata["foss_nsas_da.timestamps"] = [record["timestamp"] for record in records]
    metadata["foss_nsas_da.timestamp_words"] = [record["timestamp_words"] for record in records]
    metadata["foss_nsas_da.acquisition_words"] = [record["acquisition"] for record in records]
    metadata["foss_nsas_da.math_word"] = header["math"]
    metadata["foss_nsas_da.extra_year_word"] = header["extra_year"]
    metadata["foss_nsas_da.transducers"] = [record["transducers"] for record in records]
    metadata["foss_nsas_da.header_hex"] = data[:HEADER_BYTES].hex()
    metadata["foss_nsas_da.padding_hex"] = data[OFFSET_SPECTRUM + 4 * points : stride].hex()
    metadata["x.unit"] = "nm"
    metadata["y.unit"] = "absorbance"

    if header["constituents"] == 0:
        metadata["foss_nsas_da.reference_file_ignored"] = "the records declare no constituent"
    else:
        targets, cn_note = _read_companion(path, count, header["constituents"])
        if targets is None:
            metadata["foss_nsas_da.missing_reference_file"] = cn_note is None
            if cn_note:
                metadata["foss_nsas_da.reference_error"] = cn_note
        else:
            metadata["foss_nsas_da.constituent_names"] = targets["names"]
            metadata["foss_nsas_da.targets"] = targets["rows"]
            metadata["foss_nsas_da.reference_rows"] = targets["rows_count"]
            metadata["foss_nsas_da.reference_slots"] = targets["slots"]
            metadata["foss_nsas_da.cn_header_hex"] = targets["header_hex"]

    return Dataset.from_arrays(
        axis,
        y,
        unit="nm",
        label="wavelength",
        metadata=metadata,
        provenance=Provenance(
            format_name="foss-nsas-da",
            producer="FOSS NIRSystems NSAS / Rapitec",
            source_path=str(path),
            notes=("NSAS .DA observed layout",),
        ),
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head matches one of the observed ``.DA`` geometries.

    The check is content driven: an instrument word, a known point count with
    its wavelength bounds, a plausible acquisition clock and a constituent
    count inside the slot limit. The extension is not used.
    """
    if len(head) < HEADER_BYTES:
        return False
    if _u16(head, OFFSET_INSTRUMENT) not in INSTRUMENT_WORDS:
        return False
    points = _u16(head, OFFSET_POINTS)
    if points not in GEOMETRIES:
        return False
    start, end = GEOMETRIES[points]
    if _u16(head, OFFSET_WAVELENGTH_START) != start:
        return False
    if _u16(head, OFFSET_WAVELENGTH_END) != end:
        return False
    if _u16(head, OFFSET_CONSTITUENTS) > MAX_CONSTITUENTS:
        return False
    day, month, _year, hour, minute, second = struct.unpack_from(
        f"<{len(TIMESTAMP_WORDS)}H", head, OFFSET_TIMESTAMP
    )
    return 1 <= day <= 31 and 1 <= month <= 12 and hour < 24 and minute < 60 and second < 60


def _record_header(raw: bytes) -> dict:
    """Decode the fixed header of one record."""
    if len(raw) < HEADER_BYTES:
        raise FormatError(
            "the .DA record header is truncated",
            offset=len(raw),
            format_name="foss-nsas-da",
        )
    points = _u16(raw, OFFSET_POINTS)
    if points in REJECTED_GEOMETRIES:
        raise FormatError(
            f"the {REJECTED_GEOMETRIES[points]} geometry ({points} points) is recognised "
            "but not supported by this reader",
            offset=OFFSET_POINTS,
            format_name="foss-nsas-da",
        )
    if points not in GEOMETRIES:
        raise FormatError(
            f"unsupported .DA geometry: {points} points; supported point counts are "
            f"{', '.join(str(value) for value in SUPPORTED_POINT_COUNTS)}",
            offset=OFFSET_POINTS,
            format_name="foss-nsas-da",
        )
    start, end = GEOMETRIES[points]
    if _u16(raw, OFFSET_WAVELENGTH_START) != start or _u16(raw, OFFSET_WAVELENGTH_END) != end:
        raise FormatError(
            "the .DA wavelength bounds do not match the point count",
            offset=OFFSET_WAVELENGTH_START,
            format_name="foss-nsas-da",
        )
    constituents = _u16(raw, OFFSET_CONSTITUENTS)
    if constituents > MAX_CONSTITUENTS:
        raise FormatError(
            f"the .DA record declares {constituents} constituents",
            offset=OFFSET_CONSTITUENTS,
            format_name="foss-nsas-da",
        )
    words = struct.unpack_from(f"<{len(TIMESTAMP_WORDS)}H", raw, OFFSET_TIMESTAMP)
    return {
        "instrument": _u16(raw, OFFSET_INSTRUMENT),
        "record_number": _u16(raw, OFFSET_RECORD_NUMBER),
        "sample_id": raw[OFFSET_SAMPLE_ID : OFFSET_SAMPLE_ID + LENGTH_SAMPLE_ID]
        .split(b"\x00", 1)[0]
        .decode("latin-1", errors="replace")
        .strip(),
        "points": points,
        "wavelength_start": start,
        "wavelength_end": end,
        "acquisition": list(struct.unpack_from("<2H", raw, OFFSET_ACQUISITION)),
        "math": _u16(raw, OFFSET_MATH),
        "constituents": constituents,
        "scans": _u16(raw, OFFSET_SCANS),
        "extra_year": _u16(raw, OFFSET_EXTRA_YEAR),
        "transducers": [
            round(float(value), 6)
            for value in struct.unpack_from(f"<{TRANSDUCER_COUNT}f", raw, OFFSET_TRANSDUCERS)
        ],
        "timestamp_words": list(words),
        "timestamp": _timestamp(words),
    }


def _timestamp(words: tuple) -> str | None:
    """Format the acquisition clock when all six words are plausible."""
    day, month, year, hour, minute, second = (int(value) for value in words)
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return None
    if hour > 23 or minute > 59 or second > 59:
        return None
    if year < 100:
        return None
    try:
        return datetime(year, month, day, hour, minute, second).isoformat(sep=" ")
    except ValueError:
        return None


def _read_companion(path: Path, rows: int, constituents: int) -> tuple[dict | None, str | None]:
    """Read the optional same-basename ``.CN`` reference file.

    Zero is a legal reference value, so it is never treated as missing. Only the
    first ``constituents`` of the 32 float32 slots per row are read; the extra
    slots are outside the declared record and may hold padding or stale values.
    """
    companion = _companion_path(path)
    if companion is None:
        return None, None
    raw = companion.read_bytes()
    if len(raw) < CN_HEADER_BYTES:
        return None, "the .CN file is shorter than its header"
    body = len(raw) - CN_HEADER_BYTES
    if body % CN_ROW_BYTES:
        return None, "the .CN rows are not aligned to 128 bytes"
    row_count = body // CN_ROW_BYTES
    if row_count != rows:
        return None, f"the .CN file holds {row_count} rows for {rows} .DA records"

    names = []
    for slot in range(CN_SLOTS):
        offset = slot * CN_NAME_BYTES
        name = raw[offset : offset + CN_NAME_BYTES].decode("latin-1", errors="replace")
        clean = name.split("\x00", 1)[0].strip()
        names.append(clean.lower().replace(" ", "_") or f"constituent_{slot + 1}")

    targets: list[dict[str, float]] = []
    for index in range(row_count):
        offset = CN_HEADER_BYTES + index * CN_ROW_BYTES
        values = np.frombuffer(raw, dtype="<f4", count=CN_SLOTS, offset=offset)
        if not np.all(np.isfinite(values[:constituents])):
            return None, f".CN row {index} holds a non-finite reference value"
        targets.append({names[slot]: float(values[slot]) for slot in range(constituents)})
    return {
        "names": names[:constituents],
        "rows": targets,
        "rows_count": row_count,
        "slots": CN_SLOTS,
        "header_hex": raw[:CN_HEADER_BYTES].hex(),
    }, None


def _companion_path(path: Path) -> Path | None:
    """Find the ``.CN`` file next to the ``.DA`` file, case insensitively."""
    try:
        siblings = list(path.parent.iterdir())
    except OSError:
        return None
    for candidate in siblings:
        if candidate.suffix.lower() != CN_EXTENSION:
            continue
        if candidate.stem.lower() != path.stem.lower():
            continue
        if candidate != path:
            return candidate
    return None


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


__all__ = ["EXTENSIONS", "detect", "read_nsas_da"]
