"""Deterministic Bruker BES3T / ESP EPR fixture generator."""

from __future__ import annotations

from pathlib import Path

import numpy as np


def _signal(n_points: int, centre: float, width: float, *, derivative: bool = True) -> np.ndarray:
    x = np.linspace(centre - width, centre + width, n_points)
    if derivative:
        return (
            -2.0
            * (x - centre)
            / (width / 3.0) ** 2
            * np.exp(-(((x - centre) / (width / 3.0)) ** 2))
        )
    return np.exp(-(((x - centre) / (width / 3.0)) ** 2))


def build_bes3t_descriptor(
    *,
    n_points: int = 256,
    xmin: float = 330.0,
    xwid: float = 20.0,
    unit: str = "mT",
    complex_data: bool = False,
    byte_order: str = "LIT",
    item_format: str = "F",
) -> bytes:
    """Build a BES3T ``.DSC`` descriptor."""
    lines = [
        "#DESC\t1.0",
        "*DESC",
        "DSRC\tBES3T",
        "TITL\tsynthetic BES3T spectrum",
        "BSEQ\t" + byte_order,
        "IKKF\t" + ("CPLX" if complex_data else "REAL"),
        "IRFMT\t" + item_format,
        "IIFMT\t" + item_format,
        "XTYP\tIDX",
        "YTYP\tNODATA",
        "ZTYP\tNODATA",
        f"XPTS\t{n_points}",
        f"XMIN\t{xmin}",
        f"XWID\t{xwid}",
        f"XUNI\t{unit}",
        "YPTS\t1",
        "YMIN\t0.0",
        "YWID\t0.0",
        "YUNI\tpoints",
        "ZPTS\t1",
        "#SPL\t1.0",
        "*SPL",
        "OPER\tsynthetic",
        "MWFQ\t9.65e9",
        "STMP\t2024/01/02 03:04:05",
        "#DSRC",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def build_bes3t_data(
    *,
    n_points: int = 256,
    complex_data: bool = False,
    byte_order: str = "LIT",
    item_format: str = "F",
) -> bytes:
    """Build the headerless BES3T ``.DTA`` payload."""
    dtype = np.dtype(item_format).newbyteorder(">" if byte_order == "BIG" else "<")
    values = _signal(n_points, 340.0, 10.0)
    if not complex_data:
        return values.astype(dtype).tobytes()
    imaginary = _signal(n_points, 340.0, 10.0, derivative=False)
    interleaved = np.empty(2 * n_points, dtype=dtype)
    interleaved[0::2] = values
    interleaved[1::2] = imaginary
    return interleaved.tobytes()


def build_esp_par(
    *,
    n_points: int = 256,
    xmin: float = 330.0,
    xwid: float = 20.0,
    unit: str = "mT",
    dos_format: bool = True,
    jss: int = 0,
) -> bytes:
    """Build a legacy ESP/WinEPR ``.par`` parameter file."""
    lines = ["DOS\tFormat" if dos_format else "DSRC\tESP"]
    lines += [
        "JSS\t" + str(jss),
        "ANZ\t" + str(n_points),
        "XPTS\t" + str(n_points),
        f"XMIN\t{xmin}",
        f"XWID\t{xwid}",
        f"XUNI\t{unit}",
        "MWFQ\t9.65E+09",
        "STMP\t2024/01/02 03:04:05",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def build_esp_spc(
    *, n_points: int = 256, dos_format: bool = True, complex_data: bool = False
) -> bytes:
    """Build the headerless ESP ``.spc`` payload."""
    dtype = np.dtype("<f4" if dos_format else ">i4")
    values = _signal(n_points, 340.0, 10.0)
    if not complex_data:
        return values.astype(dtype).tobytes()
    imaginary = _signal(n_points, 340.0, 10.0, derivative=False)
    interleaved = np.empty(2 * n_points, dtype=dtype)
    interleaved[0::2] = values
    interleaved[1::2] = imaginary
    return interleaved.tobytes()


def build_bes3t_pair(
    tmp_path: Path | str,
    *,
    stem: str = "sample",
    n_points: int = 256,
    xmin: float = 330.0,
    xwid: float = 20.0,
    unit: str = "mT",
    complex_data: bool = False,
    byte_order: str = "LIT",
    item_format: str = "F",
) -> Path:
    """Write a ``.dsc``/``.dta`` pair and return the descriptor path."""
    folder = Path(tmp_path)
    folder.mkdir(parents=True, exist_ok=True)
    descriptor = folder / f"{stem}.dsc"
    descriptor.write_bytes(
        build_bes3t_descriptor(
            n_points=n_points,
            xmin=xmin,
            xwid=xwid,
            unit=unit,
            complex_data=complex_data,
            byte_order=byte_order,
            item_format=item_format,
        )
    )
    (folder / f"{stem}.dta").write_bytes(
        build_bes3t_data(
            n_points=n_points,
            complex_data=complex_data,
            byte_order=byte_order,
            item_format=item_format,
        )
    )
    return descriptor


def build_esp_pair(
    tmp_path: Path | str,
    *,
    stem: str = "sample",
    n_points: int = 256,
    xmin: float = 330.0,
    xwid: float = 20.0,
    unit: str = "mT",
    dos_format: bool = True,
    jss: int = 0,
    complex_data: bool = False,
) -> Path:
    """Write a ``.par``/``.spc`` pair and return the parameter path."""
    folder = Path(tmp_path)
    folder.mkdir(parents=True, exist_ok=True)
    par = folder / f"{stem}.par"
    par.write_bytes(
        build_esp_par(
            n_points=n_points,
            xmin=xmin,
            xwid=xwid,
            unit=unit,
            dos_format=dos_format,
            jss=jss,
        )
    )
    (folder / f"{stem}.spc").write_bytes(
        build_esp_spc(n_points=n_points, dos_format=dos_format, complex_data=complex_data)
    )
    return par


def generate_bruker_bes3t(path: Path | str) -> None:
    """Write a deterministic BES3T fixture (and its companion)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    suffix = target.suffix.lower()
    if suffix == ".par":
        target.write_bytes(build_esp_par())
        target.with_suffix(".spc").write_bytes(build_esp_spc())
    elif suffix in (".dsc", ""):
        target = target.with_suffix(".dsc") if not suffix else target
        target.write_bytes(build_bes3t_descriptor())
        target.with_suffix(".dta").write_bytes(build_bes3t_data())
    else:
        raise ValueError(f"cannot generate a BES3T fixture for {target.name!r}")
