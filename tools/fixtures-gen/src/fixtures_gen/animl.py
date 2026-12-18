"""Deterministic AnIML fixture generator.

The document follows the AnIML envelope: ``SampleSet``, ``Experiment`` with a
``SeriesSet``, a ``Series`` that names the axis categories, and one
``IndividualResults``/``ResultSet``/``Data`` block per measured spectrum with a
numeric array plus its unit for each axis.
"""

from __future__ import annotations

import math
from pathlib import Path

#: Namespace of the generated document.
NAMESPACE = "urn:org:spectra-io:animl:fixture:1:0"


def wavelengths(*, n_points: int = 32, start: float = 400.0, step: float = 10.0) -> list[float]:
    return [round(start + step * index, 3) for index in range(n_points)]


def absorbance(axis: list[float], *, scale: float = 1.0) -> list[float]:
    return [round(scale * 0.8 * math.exp(-(((value - 560.0) / 45.0) ** 2)), 6) for value in axis]


def _result_set(axis: list[float], values: list[float], *, x_unit: str, y_unit: str) -> str:
    return (
        "              <ResultSet>\n"
        "                <Data>\n"
        f'                  <Float64Array size="{len(axis)}">'
        f"{' '.join(f'{value:.6f}' for value in axis)}</Float64Array>\n"
        f'                  <Unit label="{x_unit}"/>\n'
        f'                  <Float64Array size="{len(values)}">'
        f"{' '.join(f'{value:.6f}' for value in values)}</Float64Array>\n"
        f'                  <Unit label="{y_unit}"/>\n'
        "                </Data>\n"
        "              </ResultSet>\n"
    )


def _individual_results(result_sets: list[str]) -> str:
    body = "".join(
        f"            <IndividualResults>\n{result_set}            </IndividualResults>\n"
        for result_set in result_sets
    )
    return body


def build_animl(
    *,
    n_points: int = 32,
    n_spectra: int = 1,
    reverse: bool = False,
    sample_id: str = "SAMPLE-1",
    technique: str = "UV/VIS Spectroscopy",
) -> str:
    """Build one deterministic AnIML document."""
    axis = wavelengths(n_points=n_points)
    if reverse:
        axis = axis[::-1]
    results = [
        _result_set(
            axis,
            absorbance(axis, scale=1.0 + 0.1 * index),
            x_unit="nm",
            y_unit="1",
        )
        for index in range(n_spectra)
    ]

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<AnIML version="1.0" xmlns="{NAMESPACE}">\n'
        "  <SampleSet>\n"
        f'    <Sample id="sample-1" sampleID="{sample_id}">\n'
        f"      <SampleID>{sample_id}</SampleID>\n"
        "    </Sample>\n"
        "  </SampleSet>\n"
        '  <Experiment id="experiment-1">\n'
        "    <SeriesSet>\n"
        f'      <Series name="Spectrum" technique="{technique}">\n'
        '        <Measurement id="measurement-1">\n'
        "          <Result>\n"
        "            <SeriesSet>\n"
        '              <Series name="Spectrum" xAxisCategory="Wavelength" '
        'yAxisCategory="Absorbance">\n'
        f"{_individual_results(results)}"
        "              </Series>\n"
        "            </SeriesSet>\n"
        "          </Result>\n"
        "        </Measurement>\n"
        "      </Series>\n"
        "    </SeriesSet>\n"
        "  </Experiment>\n"
        "</AnIML>\n"
    )


def build_animl_uneven_axes() -> str:
    """Two spectra on different axes, which cannot share one signal."""
    first = wavelengths(n_points=16)
    second = wavelengths(n_points=24, start=380.0, step=5.0)
    results = [
        _result_set(first, absorbance(first), x_unit="nm", y_unit="1"),
        _result_set(second, absorbance(second, scale=2.0), x_unit="nm", y_unit="1"),
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<AnIML version="1.0" xmlns="{NAMESPACE}">\n'
        '  <Experiment id="experiment-1">\n'
        "    <SeriesSet>\n"
        '      <Series name="Spectrum" technique="UV/VIS Spectroscopy">\n'
        '        <Measurement id="measurement-1">\n'
        "          <Result>\n"
        "            <SeriesSet>\n"
        '              <Series name="Spectrum" xAxisCategory="Wavelength" '
        'yAxisCategory="Absorbance">\n'
        f"{_individual_results(results)}"
        "              </Series>\n"
        "            </SeriesSet>\n"
        "          </Result>\n"
        "        </Measurement>\n"
        "      </Series>\n"
        "    </SeriesSet>\n"
        "  </Experiment>\n"
        "</AnIML>\n"
    )


def generate_animl(path: Path | str) -> None:
    """Write a deterministic AnIML fixture."""
    Path(path).write_text(build_animl(), encoding="utf-8", newline="\n")
