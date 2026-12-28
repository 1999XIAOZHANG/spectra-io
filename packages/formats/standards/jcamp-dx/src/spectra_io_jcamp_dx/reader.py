"""Read JCAMP-DX files into the canonical Dataset.

Two data layouts are supported:

* ``##XYDATA=XY``: interleaved x/y pairs, one block per series.
* ``##DATA TABLE= (X++(R..R)), XYDATA`` inside an ``##NTUPLES`` block, which is
  what Bruker TopSpin writes for 1D NMR: one page per dependent variable (the
  real and the imaginary part), an X value at the start of every line and the Y
  values in ASDF compression (SQZ for absolute values, DIF for differences).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata

from .constants import (
    DATA_TABLE_PATTERN,
    DIF_DIGITS,
    DUP_DIGITS,
    FRACTION_DIGITS,
    KEY_DATA_TABLE,
    KEY_DATATYPE,
    KEY_DATATYPE_ALIAS,
    KEY_FACTOR,
    KEY_SYMBOL,
    KEY_TITLE,
    KEY_UNITS,
    KEY_VAR_DIM,
    KEY_VAR_NAME,
    KEY_XFACTOR,
    KEY_XOFFSET,
    KEY_XUNITS,
    KEY_XYDATA,
    KEY_XYPOINTS,
    KEY_YFACTOR,
    KEY_YOFFSET,
    KEY_YUNITS,
    SQZ_DIGITS,
    UNSUPPORTED_ENCODINGS,
    XY,
)

#: ``##DATA TABLE= (X++(R..R)), XYDATA`` -> the dependent variable and its type.
_DATA_TABLE = re.compile(DATA_TABLE_PATTERN)

#: A leading X value: an optional sign, digits and at most one decimal point.
_LEADING_NUMBER = re.compile(r"[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)")


@dataclass
class _Page:
    """One NTUPLES page: the raw lines of a ``##DATA TABLE`` block."""

    #: Line number of the ``##DATA TABLE`` record, used in error messages.
    line_number: int
    #: Symbol of the dependent variable, e.g. ``R`` or ``I``.
    symbol: str
    #: ``(line number, X of the line, ASDF tokens)`` for every data line.
    lines: list[tuple[int, float, list[tuple[bool, float]]]] = field(default_factory=list)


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
    pages: list[_Page] = []
    current: list[float] | None = None
    page: _Page | None = None

    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("##"):
            key, _, value = line[2:].partition("=")
            key = key.strip().upper()
            value = value.strip()
            page = None
            if key == KEY_DATA_TABLE:
                page = _Page(
                    line_number=line_number,
                    symbol=_data_table_symbol(value, line_number),
                )
                pages.append(page)
                current = None
            elif key == KEY_XYDATA:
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
            header[KEY_DATATYPE if key == KEY_DATATYPE_ALIAS else key] = value
            continue
        if line.startswith("#") or line.startswith("$"):
            continue
        if page is not None:
            page.lines.append(_page_line(line, line_number))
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

    if pages and segments:
        raise FormatError(
            "file mixes ##XYDATA blocks and NTUPLES data tables",
            format_name="jcamp-dx",
        )
    if pages:
        return _dataset_from_pages(pages, header, xypoints)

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

    metadata = _metadata(header, xypoints)
    if KEY_XUNITS in header:
        metadata["x.unit"] = header[KEY_XUNITS]
    if KEY_YUNITS in header:
        metadata["y.unit"] = header[KEY_YUNITS]

    return Dataset(
        x=Axis(x, unit=header.get(KEY_XUNITS), label="x"),
        y=y,
        metadata=metadata,
    )


def _dataset_from_pages(
    pages: list[_Page],
    header: dict[str, str],
    xypoints: list[str],
) -> Dataset:
    """Turn the NTUPLES pages into one signal with one series per page."""
    symbols = _split(header.get(KEY_SYMBOL))
    names = _split(header.get(KEY_VAR_NAME))
    units = _split(header.get(KEY_UNITS))
    factors = _numbers(header.get(KEY_FACTOR), KEY_FACTOR)
    dims = _integers(header.get(KEY_VAR_DIM), KEY_VAR_DIM)

    x_position = _symbol_position(symbols, "X", default=0)
    x_factor = factors[x_position] if x_position < len(factors) else 1.0
    x_unit = units[x_position] if x_position < len(units) else None

    axis: np.ndarray | None = None
    columns: list[np.ndarray] = []
    series: list[str] = []
    y_units: list[str] = []
    for page in pages:
        position = _symbol_position(symbols, page.symbol, default=None)
        if position is None:
            raise FormatError(
                f"line {page.line_number}: symbol {page.symbol!r} is not declared in "
                f"##SYMBOL= {header.get(KEY_SYMBOL, '')!r}",
                offset=page.line_number,
                format_name="jcamp-dx",
            )
        dim = dims[position] if position < len(dims) else None
        factor = factors[position] if position < len(factors) else 1.0
        indices, values = _decode_page(page, dim)

        page_axis = indices * x_factor
        if axis is None:
            axis = page_axis
        elif page_axis.size != axis.size:
            raise FormatError(
                f"line {page.line_number}: the page has {page_axis.size} points, "
                f"the first page has {axis.size}",
                offset=page.line_number,
                format_name="jcamp-dx",
            )
        columns.append(values * factor)
        series.append(names[position] if position < len(names) else page.symbol)
        if position < len(units):
            y_units.append(units[position])

    assert axis is not None  # every page sets it; empty ``pages`` never gets here

    y = np.column_stack(columns)
    if y.shape[1] == 1:
        y = y[:, 0]

    metadata = _metadata(header, xypoints)
    metadata["jdx.symbols"] = symbols
    metadata["jdx.series"] = series
    if x_unit:
        metadata["x.unit"] = x_unit
    if y_units:
        metadata["y.unit"] = y_units[0]

    return Dataset(
        x=Axis(axis, unit=x_unit, label="x"),
        y=y,
        metadata=metadata,
    )


def _decode_page(page: _Page, dim: int | None) -> tuple[np.ndarray, np.ndarray]:
    """Decode one page into (X index per point, Y values)."""
    if not page.lines:
        raise FormatError(
            f"line {page.line_number}: the NTUPLES page has no data lines",
            offset=page.line_number,
            format_name="jcamp-dx",
        )

    values: list[float] = []
    counts: list[int] = []
    current: float | None = None

    for position, (line_number, x_value, tokens) in enumerate(page.lines):
        if position + 1 < len(page.lines):
            # The X of the next line is the first index this line does not hold.
            expected = int(round(abs(page.lines[position + 1][1] - x_value)))
        elif dim is not None and dim > len(values):
            expected = dim - len(values)
        else:
            expected = len(tokens)
        if expected < 1:
            raise FormatError(
                f"line {line_number}: the X column does not advance",
                offset=line_number,
                format_name="jcamp-dx",
            )

        decoded: list[float] = []
        for absolute, magnitude in tokens:
            current = magnitude if absolute or current is None else current + magnitude
            decoded.append(current)

        if len(decoded) == expected + 1:
            # Bruker repeats the next line's first value at the end of a line, so
            # the last value of such a line is redundant.
            decoded.pop()
            current = decoded[-1] if decoded else current
        elif len(decoded) != expected:
            raise FormatError(
                f"line {line_number}: {len(decoded)} values but the X column implies {expected}",
                offset=line_number,
                format_name="jcamp-dx",
            )

        values.extend(decoded)
        counts.append(len(decoded))

    if dim is not None and len(values) != dim:
        raise FormatError(
            f"line {page.line_number}: the page holds {len(values)} values but VAR_DIM says {dim}",
            offset=page.line_number,
            format_name="jcamp-dx",
        )

    first_x = page.lines[0][1]
    step = (page.lines[1][1] - first_x) / counts[0] if len(page.lines) > 1 else 1.0
    if step == 0 or not np.isfinite(step):
        raise FormatError(
            f"line {page.line_number}: the X column does not advance between points",
            offset=page.line_number,
            format_name="jcamp-dx",
        )

    indices = first_x + step * np.arange(len(values), dtype=np.float64)
    return indices, np.asarray(values, dtype=np.float64)


def _page_line(line: str, line_number: int) -> tuple[int, float, list[tuple[bool, float]]]:
    """Split one ``##DATA TABLE`` line into its X value and ASDF tokens."""
    match = _LEADING_NUMBER.match(line)
    if match is None:
        raise FormatError(
            f"line {line_number}: the DATA TABLE line has no X value",
            offset=line_number,
            format_name="jcamp-dx",
        )
    x_value = float(match.group(0))

    tokens: list[tuple[bool, float]] = []
    position = match.end()
    while position < len(line):
        char = line[position]
        if char in SQZ_DIGITS:
            absolute, text = True, str(SQZ_DIGITS[char])
        elif char in DIF_DIGITS:
            absolute, text = False, str(DIF_DIGITS[char])
        elif char in DUP_DIGITS:
            raise FormatError(
                f"line {line_number}: DUP compression ({char!r}) is not supported",
                offset=line_number,
                format_name="jcamp-dx",
            )
        else:
            raise FormatError(
                f"line {line_number}: unexpected character {char!r} in a DATA TABLE line "
                "(values must be ASDF compressed)",
                offset=line_number,
                format_name="jcamp-dx",
            )
        position += 1
        start = position
        while position < len(line) and line[position] in FRACTION_DIGITS:
            position += 1
        tokens.append((absolute, float(text + line[start:position])))

    return line_number, x_value, tokens


def _data_table_symbol(value: str, line_number: int) -> str:
    """Return the dependent variable of a ``##DATA TABLE`` record."""
    match = _DATA_TABLE.fullmatch(value)
    if match is None:
        raise FormatError(
            f"line {line_number}: DATA TABLE form {value!r} is not supported "
            "(only (X++(R..R)) with differences)",
            offset=line_number,
            format_name="jcamp-dx",
        )
    return match.group("symbol")


def _metadata(header: dict[str, str], xypoints: list[str]) -> Metadata:
    metadata = Metadata()
    for key, value in header.items():
        if key in {KEY_XYDATA, KEY_XYPOINTS, KEY_DATA_TABLE}:
            continue
        metadata[f"jdx.{key.lower()}"] = value
    if xypoints:
        metadata["jdx.xypoints"] = xypoints
    if KEY_TITLE in header:
        metadata["title"] = header[KEY_TITLE]
    if KEY_DATATYPE in header:
        metadata["datatype"] = header[KEY_DATATYPE]
    return metadata


def _number(header: dict[str, str], key: str, default: float) -> float:
    if key not in header:
        return default
    try:
        return float(header[key])
    except ValueError as exc:
        raise FormatError(f"{key}={header[key]!r} is not a number", format_name="jcamp-dx") from exc


def _split(value: str | None) -> list[str]:
    """Split a comma separated NTUPLES record such as ``SYMBOL= X, R, I``."""
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _numbers(value: str | None, key: str) -> list[float]:
    items = _split(value)
    try:
        return [float(item) for item in items]
    except ValueError as exc:
        raise FormatError(
            f"{key}={value!r} holds a value that is not a number", format_name="jcamp-dx"
        ) from exc


def _integers(value: str | None, key: str) -> list[int]:
    items = _split(value)
    try:
        return [int(float(item)) for item in items]
    except ValueError as exc:
        raise FormatError(
            f"{key}={value!r} holds a value that is not an integer", format_name="jcamp-dx"
        ) from exc


def _symbol_position(symbols: list[str], symbol: str, default: int | None) -> int | None:
    if symbol in symbols:
        return symbols.index(symbol)
    return default
