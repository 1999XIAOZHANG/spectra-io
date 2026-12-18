"""Deterministic TriVista ``.tvf`` fixture generator.

The generator reproduces the documented VistaControl layout: an ``XmlMain``
root, a ``Documents`` section with one ``Document``, an ASCII ``xDim`` axis, an
ASCII ``Data`` frame block and an escaped ``InfoSerialized`` metadata fragment.
"""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape


def axis_values(*, n_points: int = 64, start: float = 500.0, step: float = 1.0) -> list[float]:
    """A strictly ascending wavelength axis with a small spacing drift."""
    return [round(start + step * index + 0.002 * index * index, 4) for index in range(n_points)]


def frame_values(axis: list[float], *, scale: float = 1.0, offset: float = 0.0) -> list[float]:
    """A Gaussian band around 532 nm on the given axis."""
    return [
        round(scale * 1200.0 * math.exp(-(((value - 532.0) / 9.0) ** 2)) + offset, 6)
        for value in axis
    ]


def _items(name: str, items: list[tuple[str, str]]) -> str:
    body = "".join(f'<Item Name="{key}" Value="{value}"/>' for key, value in items)
    return f'<Group Name="{name}"><Items>{body}</Items></Group>'


def _info_xml(*, n_frames: int, laser_nm: float = 532.0) -> str:
    groups = "".join(
        [
            _items(
                "Detector",
                [
                    ("Name", "Spec-10:100BR"),
                    ("No_of_Frames", str(n_frames)),
                    ("No_of_Accumulations", "10"),
                    ("Detector_Temperature", "-70.0"),
                    ("Exposure_Time_(ms)", "250.0"),
                    ("Calc_Average", "1"),
                ],
            ),
            _items(
                "Calibration",
                [
                    ("Laser_Wavelength", f"{laser_nm}"),
                    ("Central_Wavelength", "532.0"),
                ],
            ),
            _items("Experiment", [("Type", "Raman"), ("Overlap (%)", "5.0")]),
        ]
    )
    return f'<Info Version="1"><Groups>{groups}</Groups></Info>'


def build_trivista_tvf(
    *,
    n_points: int = 64,
    n_frames: int = 1,
    unit: str = "Nanometer",
    laser_nm: float = 532.0,
    reverse: bool = False,
) -> str:
    """Build one deterministic ``.tvf`` document."""
    axis = axis_values(n_points=n_points)
    frames = [
        frame_values(
            axis,
            scale=1.0 + 0.05 * index,
            offset=0.5 * index,
        )
        for index in range(n_frames)
    ]
    if reverse:
        axis = axis[::-1]
        frames = [frame[::-1] for frame in frames]

    frame_xml = "".join(
        '<Frame TimeStamp="{}">{}</Frame>'.format(
            638000000000000000 + index * 40000000,
            ";".join(f"{value:.6f}" for value in frame),
        )
        for index, frame in enumerate(frames)
    )
    value_array = "|".join([str(len(axis)), *[f"{value:.4f}" for value in axis]])

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<XmlMain>\n"
        "  <Hardware>\n"
        '    <Detectors><Detector Name="Spec-10:100BR" Serialnumber="S1234"/></Detectors>\n'
        '    <LightSources><LightSource Name="Laser">'
        f"<Wavelengths><Value_0>{laser_nm}</Value_0></Wavelengths>"
        "</LightSource></LightSources>\n"
        "  </Hardware>\n"
        "  <Documents>\n"
        '    <Document Label="Intensity" DataLabel="Counts" '
        'RecordTime="18/12/2026 10:15:30.5">\n'
        f"      <Data>{frame_xml}</Data>\n"
        "      <xDim>\n"
        f'        <Dim ValueArray="{value_array}" Unit="{unit}"/>\n'
        "      </xDim>\n"
        f"      <InfoSerialized>{escape(_info_xml(n_frames=n_frames, laser_nm=laser_nm))}"
        "</InfoSerialized>\n"
        "    </Document>\n"
        "  </Documents>\n"
        "</XmlMain>\n"
    )


def generate_trivista_tvf(path: Path | str) -> None:
    """Write a deterministic single spectrum ``.tvf`` fixture."""
    Path(path).write_text(build_trivista_tvf(), encoding="utf-8", newline="\n")
