"""Deterministic PANalytical XRDML fixture generator.

The document uses the ``1.6`` namespace, a sample block, a used wavelength
block and two scans: a wide survey and a narrow window. A second builder emits
an explicit ``<position>`` list, and a third emits a descending scan.
"""

from __future__ import annotations

import math
from pathlib import Path

#: Namespace of the generated documents.
NAMESPACE = "http://www.xrdml.com/XRDMeasurement/1.6"

#: Peak positions, widths and heights of the synthetic pattern.
PEAKS = (
    (21.4, 0.20, 900.0),
    (27.2, 0.16, 420.0),
    (35.0, 0.22, 260.0),
)


def angles(*, start: float, stop: float, step: float) -> list[float]:
    count = int(round((stop - start) / step)) + 1
    return [round(start + step * index, 4) for index in range(count)]


def counts(axis: list[float], *, scale: float = 1.0) -> list[float]:
    values: list[float] = []
    for value in axis:
        total = 40.0 + 0.15 * value
        for centre, width, height in PEAKS:
            total += height * math.exp(-0.5 * ((value - centre) / width) ** 2)
        values.append(round(scale * total, 1))
    return values


def _intensities(values: list[float]) -> str:
    return " ".join(f"{value:.1f}" for value in values)


def _scan(
    *,
    append_number: int,
    start: float,
    stop: float,
    step: float,
    scale: float = 1.0,
    listed: bool = False,
) -> str:
    axis = angles(start=start, stop=stop, step=step)
    values = counts(axis, scale=scale)
    if listed:
        positions = "".join(f"          <position>{value:.4f}</position>\n" for value in axis)
        positions_block = (
            f'        <positions axis="2Theta" unit="deg">\n{positions}        </positions>\n'
        )
    else:
        positions_block = (
            '        <positions axis="2Theta" unit="deg">\n'
            f"          <startPosition>{start:.4f}</startPosition>\n"
            f"          <endPosition>{stop:.4f}</endPosition>\n"
            "        </positions>\n"
        )

    return (
        f'      <scan appendNumber="{append_number}" mode="Continuous" scanAxis="2Theta">\n'
        "        <header>\n"
        f'          <startPosition><theta unit="deg">{start:.4f}</theta></startPosition>\n'
        f'          <endPosition><theta unit="deg">{stop:.4f}</theta></endPosition>\n'
        f'          <stepSize><theta unit="deg">{step:.4f}</theta></stepSize>\n'
        "        </header>\n"
        "        <dataPoints>\n"
        f"{positions_block}"
        f'          <intensities unit="counts">{_intensities(values)}</intensities>\n'
        "        </dataPoints>\n"
        '        <scanTimePerStep unit="seconds">0.5</scanTimePerStep>\n'
        "      </scan>\n"
    )


def build_xrdml(*, scans: int = 2, listed: bool = False) -> str:
    """Build one XRDML document with a survey scan and optional narrow scans."""
    blocks = [
        _scan(
            append_number=1,
            start=5.0,
            stop=70.0,
            step=0.05,
            listed=listed,
        )
    ]
    if scans > 1:
        blocks.append(
            _scan(
                append_number=2,
                start=26.0,
                stop=30.0,
                step=0.02,
                scale=1.4,
                listed=listed,
            )
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<xrdMeasurements xmlns="{NAMESPACE}" status="Completed">\n'
        "  <sample>\n"
        "    <id>SYNTHETIC-XRDML</id>\n"
        "  </sample>\n"
        '  <xrdMeasurement measurementType="Scan" status="Completed">\n'
        '    <usedWavelength intended="K-Alpha 1">\n'
        '      <kAlpha1 unit="Angstrom">1.5405980</kAlpha1>\n'
        '      <kAlpha2 unit="Angstrom">1.5444260</kAlpha2>\n'
        '      <kBeta unit="Angstrom">1.3922500</kBeta>\n'
        "    </usedWavelength>\n"
        f"{''.join(blocks)}"
        "  </xrdMeasurement>\n"
        "</xrdMeasurements>\n"
    )


def build_xrdml_descending() -> str:
    """One scan whose positions run from high to low 2theta."""
    axis = angles(start=70.0, stop=5.0, step=-0.05)
    values = counts(axis)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<xrdMeasurements xmlns="{NAMESPACE}" status="Completed">\n'
        '  <xrdMeasurement measurementType="Scan" status="Completed">\n'
        '    <scan appendNumber="1" mode="Continuous" scanAxis="2Theta">\n'
        "      <dataPoints>\n"
        '        <positions axis="2Theta" unit="deg">\n'
        "          <startPosition>70.0000</startPosition>\n"
        "          <endPosition>5.0000</endPosition>\n"
        "        </positions>\n"
        f'        <intensities unit="counts">{_intensities(values)}</intensities>\n'
        "      </dataPoints>\n"
        "    </scan>\n"
        "  </xrdMeasurement>\n"
        "</xrdMeasurements>\n"
    )


def generate_xrdml(path: Path | str) -> None:
    """Write a deterministic two-scan XRDML fixture."""
    Path(path).write_text(build_xrdml(), encoding="utf-8", newline="\n")
