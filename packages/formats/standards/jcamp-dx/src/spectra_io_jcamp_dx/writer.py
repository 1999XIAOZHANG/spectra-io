"""Write JCAMP-DX files from the canonical Dataset."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Dataset

from .constants import JCAMPDX_VERSION, KEY_DATATYPE, KEY_TITLE, KEY_XUNITS, KEY_YUNITS


def write_jcamp_dx(path: Path | str, dataset: Dataset) -> None:
    """Write a dataset as a .jdx file."""
    Path(path).write_text(render_jcamp_dx(dataset), encoding="utf-8", newline="\n")


def render_jcamp_dx(dataset: Dataset) -> str:
    """Render a dataset as JCAMP-DX text."""
    lines: list[str] = []

    title = dataset.metadata.get("title") or "spectra-io export"
    lines.append(f"##{KEY_TITLE}={title}")
    lines.append(f"##{KEY_DATATYPE}=INFRARED SPECTRUM")
    lines.append(f"##JCAMPDX={JCAMPDX_VERSION}")

    x_unit = dataset.x.unit or dataset.metadata.get("x.unit")
    y_unit = dataset.metadata.get("y.unit")
    if x_unit:
        lines.append(f"##{KEY_XUNITS}={x_unit}")
    if y_unit:
        lines.append(f"##{KEY_YUNITS}={y_unit}")

    x = np.asarray(dataset.x.values, dtype=np.float64)
    series = (
        [dataset.y] if dataset.y.ndim == 1 else [dataset.y[:, i] for i in range(dataset.y.shape[1])]
    )

    start = 1
    for values in series:
        end = start + len(values) - 1
        lines.append("##XYDATA=XY")
        lines.append(f"##XYPOINTS=({start}-{end})")
        for xi, yi in zip(x, values, strict=False):
            lines.append(f"{_num(xi)} {_num(yi)}")
        start = end + 1

    lines.append("##END")
    return "\n".join(lines) + "\n"


def _num(value: float) -> str:
    """Format a float so that it round-trips exactly."""
    return repr(float(value))
