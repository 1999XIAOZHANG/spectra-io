"""Read JCAMP-DX files into the canonical Dataset."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata

from .constants import (
    KEY_DATATYPE,
    KEY_TITLE,
    KEY_XFACTOR,
    KEY_XOFFSET,
    KEY_XUNITS,
    KEY_XYDATA,
    KEY_XYPOINTS,
    KEY_YFACTOR,
    KEY_YOFFSET,
    KEY_YUNITS,
    UNSUPPORTED_ENCODINGS,
    XY,
)


def read_jcamp_dx(path: Path | str) -> Dataset:
    """Read a .jdx file."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_jcamp_dx(text, source_path=str(path))


def parse_jcamp_dx(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a JCAMP-DX file."""
    header: dict[str, str] = {}
    xypoints: list[str] = []
    segments: list[list[float]] = []
    current: list[float] | None = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("##"):
            key, _, value = line[2:].partition("=")
            key = key.strip().upper()
            value = value.strip()
            if key == KEY_XYDATA:
                encoding = value.split()[0].upper() if value else XY
                if encoding in UNSUPPORTED_ENCODINGS:
                    raise FormatError(
                        f"JCAMP-DX encoding {encoding!r} is not supported yet",
                        format_name="jcamp-dx",
                    )
                if encoding != XY:
                    raise FormatError(
                        f"unknown JCAMP-DX encoding {encoding!r}",
                        format_name="jcamp-dx",
                    )
                current = []
                segments.append(current)
            if key == KEY_XYPOINTS:
                xypoints.append(value)
            header[key] = value
            continue
        if line.startswith("#"):
            continue
        if current is None:
            continue
        for token in line.split():
            try:
                current.append(float(token))
            except ValueError as exc:
                raise FormatError(
                    f"cannot parse {token!r} as a number",
                    format_name="jcamp-dx",
                ) from exc

    if not segments:
        raise FormatError("no ##XYDATA block found", format_name="jcamp-dx")

    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    for values in segments:
        if len(values) % 2 != 0:
            raise FormatError(
                "XY block has an odd number of values",
                format_name="jcamp-dx",
            )
        array = np.asarray(values, dtype=np.float64)
        xs.append(array[0::2])
        ys.append(array[1::2])

    if len({x.size for x in xs}) != 1:
        raise FormatError(
            "XY blocks in this file have different lengths",
            format_name="jcamp-dx",
        )

    x_factor = _number(header, KEY_XFACTOR, 1.0)
    y_factor = _number(header, KEY_YFACTOR, 1.0)
    x_offset = _number(header, KEY_XOFFSET, 0.0)
    y_offset = _number(header, KEY_YOFFSET, 0.0)

    x = xs[0] * x_factor + x_offset
    y = np.column_stack([series * y_factor + y_offset for series in ys])
    if y.shape[1] == 1:
        y = y[:, 0]

    metadata = Metadata()
    for key, value in header.items():
        if key in {KEY_XYDATA, KEY_XYPOINTS}:
            continue
        metadata[f"jdx.{key.lower()}"] = value
    if xypoints:
        metadata["jdx.xypoints"] = xypoints
    if KEY_TITLE in header:
        metadata["title"] = header[KEY_TITLE]
    if KEY_DATATYPE in header:
        metadata["datatype"] = header[KEY_DATATYPE]
    if KEY_XUNITS in header:
        metadata["x.unit"] = header[KEY_XUNITS]
    if KEY_YUNITS in header:
        metadata["y.unit"] = header[KEY_YUNITS]

    return Dataset(
        x=Axis(x, unit=header.get(KEY_XUNITS), label="x"),
        y=y,
        metadata=metadata,
    )


def _number(header: dict[str, str], key: str, default: float) -> float:
    if key not in header:
        return default
    try:
        return float(header[key])
    except ValueError as exc:
        raise FormatError(f"{key}={header[key]!r} is not a number", format_name="jcamp-dx") from exc
