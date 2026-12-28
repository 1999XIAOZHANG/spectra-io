"""Deterministic JCAMP-DX fixture generator."""

from __future__ import annotations

import math
from pathlib import Path

POINTS = 256
START = 400.0
STEP = 4.0

#: Points of the NTUPLES fixture, and how many of them each data line holds.
NTUPLES_POINTS = 12
NTUPLES_PER_LINE = 6
NTUPLES_FACTOR = 0.5

#: The two dependent variables of the NTUPLES fixture, counted down from the
#: last index so the fixture also covers a descending X column.
NTUPLES_REAL = (10.0, 12.0, 15.0, 11.0, 8.0, 5.0, -2.0, -6.0, -6.0, -1.0, 3.0, 0.0)
NTUPLES_IMAG = (1.0, 2.0, 4.0, 7.0, 9.0, 6.0, 2.0, -3.0, -5.0, -3.0, 0.0, 1.0)

_SQZ = {0: "@", 1: "A", 2: "B", 3: "C", 4: "D", 5: "E", 6: "F", 7: "G", 8: "H", 9: "I"}
_DIF = {0: "%", 1: "J", 2: "K", 3: "L", 4: "M", 5: "N", 6: "O", 7: "P", 8: "Q", 9: "R"}


def values() -> tuple[list[float], list[float]]:
    """A fixed two-peak spectrum; no randomness, no timestamps."""
    xs: list[float] = []
    ys: list[float] = []
    for index in range(POINTS):
        x = round(START + STEP * index, 6)
        peak_a = math.exp(-(((x - 1000.0) / 50.0) ** 2))
        peak_b = 0.5 * math.exp(-(((x - 1600.0) / 80.0) ** 2))
        xs.append(x)
        ys.append(round(peak_a + peak_b, 10))
    return xs, ys


def ntuples_values() -> tuple[list[float], list[float], list[float]]:
    """Indices, real values and imaginary values of the NTUPLES fixture."""
    indices = [float(NTUPLES_POINTS - 1 - index) for index in range(NTUPLES_POINTS)]
    return indices, list(NTUPLES_REAL), list(NTUPLES_IMAG)


def generate_jcamp_dx(path: Path | str) -> None:
    """Write a deterministic .jdx fixture."""
    xs, ys = values()
    lines = [
        "##TITLE=synthetic jcamp-dx fixture",
        "##DATATYPE=INFRARED SPECTRUM",
        "##JCAMPDX=4.24",
        "##XUNITS=cm-1",
        "##YUNITS=counts",
        "##XYDATA=XY",
        f"##XYPOINTS=(1-{POINTS})",
    ]
    for x, y in zip(xs, ys, strict=True):
        lines.append(f"{repr(x)} {repr(y)}")
    lines.append("##END")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def generate_jcamp_dx_ntuples(path: Path | str) -> None:
    """Write a deterministic NTUPLES fixture with a real and an imaginary page."""
    indices, real, imaginary = ntuples_values()
    lines = [
        "##TITLE=synthetic ntuples fixture",
        "##JCAMPDX= 6.0         $$ Bruker NMR JCAMP-DX V2.0",
        "##DATA TYPE= NMR SPECTRUM",
        "##DATA CLASS= NTUPLES",
        "##ORIGIN= synthetic",
        "$$ Compression mode = diff/dup",
        "##NTUPLES= NMR SPECTRUM",
        "##VAR_NAME=  FREQUENCY,     SPECTRUM/REAL,   SPECTRUM/IMAG",
        "##SYMBOL=    X,             R,               I",
        "##VAR_TYPE=  INDEPENDENT,   DEPENDENT,       DEPENDENT",
        "##VAR_FORM=  AFFN,          ASDF,            ASDF",
        f"##VAR_DIM=   {NTUPLES_POINTS},         {NTUPLES_POINTS},           {NTUPLES_POINTS}",
        "##UNITS=     HZ,            ARBITRARY UNITS, ARBITRARY UNITS",
        f"##FACTOR=    {NTUPLES_FACTOR},            1,             1",
        f"##FIRST=     {indices[0] * NTUPLES_FACTOR},   {real[0]},      {imaginary[0]}",
        f"##LAST=      {indices[-1] * NTUPLES_FACTOR},            {real[-1]},      {imaginary[-1]}",
        "##PAGE= N=1",
        "##DATA TABLE= (X++(R..R)), XYDATA",
        *_page(indices, real),
        "##PAGE= N=2",
        "##DATA TABLE= (X++(I..I)), XYDATA",
        *_page(indices, imaginary),
        "##END NTUPLES=NMR SPECTRUM",
        "##END=",
    ]
    Path(path).write_text("\r\n".join(lines) + "\r\n", encoding="utf-8", newline="")


def _page(indices: list[float], dataset: list[float]) -> list[str]:
    """Encode one page, one line per ``NTUPLES_PER_LINE`` points."""
    lines: list[str] = []
    for start in range(0, len(dataset), NTUPLES_PER_LINE):
        stop = min(start + NTUPLES_PER_LINE, len(dataset))
        tokens = [_asdf(dataset[start], absolute=True)]
        for index in range(start + 1, stop):
            tokens.append(_asdf(dataset[index] - dataset[index - 1], absolute=False))
        if stop < len(dataset):
            # Bruker repeats the first value of the next line at the end of this one.
            tokens.append(_asdf(dataset[stop] - dataset[stop - 1], absolute=False))
        lines.append(f"{int(indices[start])}" + "".join(tokens))
    return lines


def _asdf(value: float, *, absolute: bool) -> str:
    """Encode one value as a SQZ (absolute) or DIF (difference) token."""
    table = _SQZ if absolute else _DIF
    digits = str(abs(int(value)))
    code = table[int(digits[0])]
    if value < 0:
        code = code.lower()
    return code + digits[1:]
