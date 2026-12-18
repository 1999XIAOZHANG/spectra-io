"""Read Bruker TopSpin ``<name>.d/`` NMR datasets.

The processed spectrum (``pdata/<procno>/1r``) is the primary signal: it is the
frequency-domain result the user normally looks at, so its role stays
``sample`` and its axis is in ppm. The raw FID (``fid``) is kept as an extra
signal with role ``fid`` and a time axis in seconds, which lets
``dataset.select(role="fid")`` recover the time-domain data without pretending
it is a spectrum.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_FID,
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    ACQUISITION_PARAMS,
    BYTE_ORDERS,
    DEFAULT_PROCESSING_NUMBER,
    FID_FILE,
    FREQUENCY_UNIT,
    ITEM_SIZE,
    PDATA_DIR,
    PROCESSED_REAL,
    PROCESSING_PARAMS,
    PRODUCER,
    SER_FILE,
    TIME_UNIT,
)

FORMAT_NAME = "bruker-topspin"

_PARAM_RE = re.compile(r"^##\$?([^=]+)=[ \t]*(.*)$")
_NUMBER_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")

_SUGGESTION = "Export the spectrum as JCAMP-DX or CSV from TopSpin and read that instead."


def read_bruker_topspin(path: Path | str) -> Dataset:
    """Read a Bruker TopSpin ``.d`` directory into a Dataset."""
    path = Path(path)
    if not path.is_dir():
        raise FormatError(
            f"{path.name} is not a TopSpin dataset directory (.d). {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    acqus_path = path / ACQUISITION_PARAMS
    if not acqus_path.is_file():
        raise FormatError(
            f"{path.name} has no acqus parameter file. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    acqus = _parse_bruker_params(acqus_path)

    fid_path = path / FID_FILE
    if not fid_path.is_file():
        if (path / SER_FILE).is_file():
            raise FormatError(
                f"{path.name} only holds a 2D 'ser' file; this release reads 1D FID "
                "datasets. " + _SUGGESTION,
                format_name=FORMAT_NAME,
            )
        raise FormatError(
            f"{path.name} has no fid or ser data file. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )

    metadata = Metadata()
    for key, value in acqus.items():
        metadata[f"acqus.{key.lower()}"] = value

    fid_signal = _read_fid(fid_path, acqus, metadata)
    processed = _read_processed(path, metadata)

    if processed is None:
        signals = (fid_signal,)
    else:
        signals = (processed, fid_signal)

    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=str(path),
        spec_revision="TopSpin",
        notes=("synthetic fixture only; no real instrument file verified",),
    )
    return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)


# --------------------------------------------------------------------------- #
# raw FID
# --------------------------------------------------------------------------- #


def _read_fid(path: Path, acqus: dict[str, str], metadata: Metadata) -> Signal:
    sw_h = _number(acqus.get("sw_h"), "SW_h")
    if sw_h is None or sw_h <= 0:
        raise FormatError(
            f"{path.parent.name}/acqus has no positive SW_h; cannot build the time axis. "
            + _SUGGESTION,
            format_name=FORMAT_NAME,
        )
    order = _byte_order(acqus.get("bytor"), "BYTORDA")
    raw = path.read_bytes()
    count = len(raw) // ITEM_SIZE
    if count < 2:
        raise FormatError(
            f"{path.name} holds {len(raw)} bytes, which is not a complex FID. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    values = np.frombuffer(raw, dtype=np.dtype(f"{order}i4"), count=count).astype(np.float64)
    real = values[0::2]
    time = np.arange(real.size, dtype=np.float64) / sw_h

    td = _number(acqus.get("td"), "TD")
    if td is not None and int(td) // 2 != real.size:
        metadata["topspin.fid.td_mismatch"] = f"TD={int(td)} but {real.size} complex points read"
    metadata["topspin.fid.complex_points"] = int(real.size)
    metadata["topspin.fid.bytes"] = len(raw)
    metadata["topspin.fid.byte_order"] = "big" if order == ">" else "little"

    return Signal(
        values=real,
        dims=("x",),
        coords={"x": Axis(time, unit=TIME_UNIT, label="time")},
        role=ROLE_FID,
        name="fid",
    )


# --------------------------------------------------------------------------- #
# processed spectrum
# --------------------------------------------------------------------------- #


def _read_processed(root: Path, metadata: Metadata) -> Signal | None:
    processed_dir = _processed_directory(root)
    if processed_dir is None:
        return None
    procs_path = processed_dir / PROCESSING_PARAMS
    if not procs_path.is_file():
        raise FormatError(
            f"{processed_dir} has 1r but no procs; cannot build a ppm axis. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    procs = _parse_bruker_params(procs_path)
    for key, value in procs.items():
        metadata[f"procs.{key.lower()}"] = value

    si = _integer(procs.get("si"), "SI")
    sw_p = _number(procs.get("sw_p"), "SW_p")
    offset = _number(procs.get("offset"), "OFFSET")
    sf = _number(procs.get("sf"), "SF")
    if sf is None:
        sf = _number(procs.get("sfo1"), "SFO1")
    if sw_p is None or sw_p <= 0 or offset is None or sf is None or sf <= 0:
        raise FormatError(
            f"{processed_dir.name}/procs is missing a usable SI/SW_p/OFFSET/SF; "
            "refusing to guess the ppm axis. " + _SUGGESTION,
            format_name=FORMAT_NAME,
        )

    raw = (processed_dir / PROCESSED_REAL).read_bytes()
    available = len(raw) // ITEM_SIZE
    if si is None:
        si = available
    if si < 1 or si > available:
        raise FormatError(
            f"{processed_dir / PROCESSED_REAL} holds {available} points but procs says SI={si}. "
            + _SUGGESTION,
            format_name=FORMAT_NAME,
        )

    order = _byte_order(procs.get("bytor"), "BYTORDP")
    values = np.frombuffer(raw, dtype=np.dtype(f"{order}i4"), count=si).astype(np.float64)
    nc_proc = _number(procs.get("nc_proc"), "NC_proc") or 0.0
    values = values * (2.0**nc_proc)

    step = sw_p / (si * sf)
    ppm = offset - np.arange(si, dtype=np.float64) * step
    if si > 1 and ppm[-1] < ppm[0]:
        values = values[::-1]
        ppm = ppm[::-1]
        metadata["topspin.x.reversed"] = True

    metadata["topspin.procno"] = processed_dir.name
    metadata["topspin.ppm.step"] = step
    return Signal(
        values=values,
        dims=("x",),
        coords={"x": Axis(ppm, unit=FREQUENCY_UNIT, label="ppm")},
        role=ROLE_SAMPLE,
        name="spectrum",
    )


def _processed_directory(root: Path) -> Path | None:
    pdata = root / PDATA_DIR
    if not pdata.is_dir():
        return None
    candidates = [
        child for child in pdata.iterdir() if child.is_dir() and (child / PROCESSED_REAL).is_file()
    ]
    if not candidates:
        return None
    default = pdata / DEFAULT_PROCESSING_NUMBER
    if default in candidates:
        return default
    return min(candidates, key=lambda item: (not item.name.isdigit(), item.name))


# --------------------------------------------------------------------------- #
# parameter files
# --------------------------------------------------------------------------- #


def _parse_bruker_params(path: Path) -> dict[str, str]:
    """Parse a Bruker ``acqus``/``procs`` parameter file.

    Lines are ``##KEY= value`` or ``##$KEY= value``; a line that does not start
    with ``##`` continues the previous value (Bruker wraps long parameter
    lists). Keys are upper-cased so lookups are case-insensitive.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    params: dict[str, str] = {}
    last_key: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        match = _PARAM_RE.match(line)
        if match:
            key = match.group(1).strip().lower()
            params[key] = match.group(2).strip()
            last_key = key
        elif last_key is not None:
            params[last_key] = f"{params[last_key]} {line}".strip()
    return params


def _number(value: str | None, key: str) -> float | None:
    if value is None:
        return None
    match = _NUMBER_RE.search(value)
    if match is None:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _integer(value: str | None, key: str) -> int | None:
    number = _number(value, key)
    return None if number is None else int(number)


def _byte_order(value: str | None, key: str) -> str:
    if value is None:
        return "<"
    number = _number(value, key)
    if number is None or int(number) not in BYTE_ORDERS:
        raise FormatError(
            f"Bruker key {key} is not 0 or 1: {value!r}",
            format_name=FORMAT_NAME,
        )
    return BYTE_ORDERS[int(number)]
